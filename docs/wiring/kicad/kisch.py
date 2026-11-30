"""Tiny KiCad 7 schematic writer: S-expression I/O, library symbol import, custom module symbols, and sheets
where every pin is connected by a short wire stub and a label or power symbol.

Coordinates are millimetres, schematic Y grows downwards, library Y grows upwards (KiCad convention).
"""
import math
import uuid as _uuid

KICAD_SYMBOLS = "/usr/share/kicad/symbols"
_NS = _uuid.UUID("6f1d2c1e-7c0a-4c55-9a0f-1b6c2a3d4e5f")


class Sym(str):
    """An unquoted S-expression atom."""


def uid(*parts):
    """Deterministic UUID, so regenerating the schematic gives identical files."""
    return str(_uuid.uuid5(_NS, "/".join(str(p) for p in parts)))


# ------------------------------------------------------------------ S-expressions
def parse(text):
    stack, cur, i, n = [], [], 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == "(":
            stack.append(cur)
            cur = []
            i += 1
        elif c == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
            i += 1
        elif c == '"':
            j, buf = i + 1, []
            while text[j] != '"':
                if text[j] == "\\":
                    nxt = text[j + 1]
                    buf.append({"n": "\n", "t": "\t"}.get(nxt, nxt))
                    j += 2
                    continue
                buf.append(text[j])
                j += 1
            cur.append("".join(buf))
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in " \t\r\n()":
                j += 1
            cur.append(Sym(text[i:j]))
            i = j
    return cur


def num(v):
    if isinstance(v, float):
        v = round(v, 4)
        if v == int(v):
            return str(int(v))
        return f"{v:.4f}".rstrip("0").rstrip(".")
    return str(v)


def dump(x, indent=0):
    if isinstance(x, list):
        if not x:
            return "()"
        simple = all(not isinstance(e, list) for e in x)
        if simple or len(dump_flat(x)) < 100:
            return dump_flat(x)
        pad = "  " * (indent + 1)
        head = dump(x[0])
        rest = []
        for e in x[1:]:
            rest.append(pad + dump(e, indent + 1) if isinstance(e, list) else pad + atom(e))
        return "(" + head + "\n" + "\n".join(rest) + ")"
    return atom(x)


def dump_flat(x):
    if isinstance(x, list):
        return "(" + " ".join(dump_flat(e) for e in x) + ")"
    return atom(x)


def atom(x):
    if isinstance(x, Sym):
        return str(x)
    if isinstance(x, (int, float)):
        return num(x)
    s = str(x).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{s}"'


def find(lst, key):
    for e in lst:
        if isinstance(e, list) and e and e[0] == key:
            return e
    return None


def find_all(lst, key):
    return [e for e in lst if isinstance(e, list) and e and e[0] == key]


S = Sym


def font(size=1.27, bold=False, italic=False):
    f = [S("font"), [S("size"), size, size]]
    if bold:
        f.append(S("bold"))
    if italic:
        f.append(S("italic"))
    return f


def effects(size=1.27, justify=None, hide=False, bold=False, italic=False):
    e = [S("effects"), font(size, bold, italic)]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify.split()])
    if hide:
        e.append(S("hide"))
    return e


# ------------------------------------------------------------------ library symbols
_lib_cache = {}


def lib_symbol(lib, name):
    """Return (sexp, pins) for an official library symbol, renamed to 'lib:name'.
    pins: {number: dict(x, y, angle, length, name, type)} in library coordinates."""
    key = (lib, name)
    if key in _lib_cache:
        return _lib_cache[key]
    text = open(f"{KICAD_SYMBOLS}/{lib}.kicad_sym", encoding="utf-8").read()
    start = text.index(f'\n  (symbol "{name}"') + 1
    depth, i, instr = 0, start, False
    while True:
        c = text[i]
        if instr:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                instr = False
        elif c == '"':
            instr = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                break
        i += 1
    sx = parse(text[start:i + 1])[0]
    if find(sx, "extends"):
        raise ValueError(f"{lib}:{name} extends another symbol; pick a base symbol")
    sx[1] = f"{lib}:{name}"
    res = (sx, pins_of(sx))
    _lib_cache[key] = res
    return res


def pins_of(sx):
    pins = {}
    for sub in find_all(sx, "symbol"):
        for p in find_all(sub, "pin"):
            at = find(p, "at")
            pins[str(find(p, "number")[1])] = dict(
                x=float(at[1]), y=float(at[2]), angle=float(at[3]) if len(at) > 3 else 0.0,
                length=float(find(p, "length")[1]), name=str(find(p, "name")[1]), type=str(p[1]))
    return pins


def module_symbol(name, ref, left=(), right=(), top=(), bottom=(), width=20.32, title=None, extra_text=(),
                  pin_len=2.54):
    """A rectangular module symbol. left/right/top/bottom: [(number, name, type)], 2.54 mm pitch.
    extra_text: lines of text drawn inside the body, below the pin rows. Returns (sexp, pins)."""
    L = pin_len
    lines = [t if isinstance(t, str) else t[2] for t in extra_text]
    nside = max(len(left), len(right), 1)
    rows = nside + 1 + (len(lines) + 1 if lines else 0)
    h = rows * 2.54
    nt = max(len(top), len(bottom))
    w = max(width, (nt + 1) * 2.54)
    x0, x1, y0, y1 = -w / 2, w / 2, h / 2, -h / 2
    # keep pin rows on the 2.54 grid: shift the body so the first pin row is at a grid line
    off = (y0 - 2.54) % 2.54
    y0, y1 = y0 - off, y1 - off
    gfx = [S("symbol"), f"{name}_0_1",
           [S("rectangle"), [S("start"), x0, y0], [S("end"), x1, y1],
            [S("stroke"), [S("width"), 0.254], [S("type"), S("default")]], [S("fill"), [S("type"), S("background")]]]]
    for k, s_ in enumerate(lines):
        gfx.append([S("text"), s_, [S("at"), 0, y0 - 2.54 * (nside + 1.5 + k), 0], effects(1.27, italic=True)])
    pinlist = [S("symbol"), f"{name}_1_1"]
    pins = {}

    def add(number, pname, ptype, x, y, angle):
        pinlist.append([S("pin"), S(ptype), S("line"), [S("at"), x, y, angle], [S("length"), L],
                        [S("name"), pname, effects()], [S("number"), number, effects()]])
        pins[number] = dict(x=x, y=y, angle=angle, length=L, name=pname, type=ptype)

    for i, (n_, pn, pt) in enumerate(left):
        add(n_, pn, pt, x0 - L, y0 - 2.54 * (i + 1), 0)
    for i, (n_, pn, pt) in enumerate(right):
        add(n_, pn, pt, x1 + L, y0 - 2.54 * (i + 1), 180)
    for i, (n_, pn, pt) in enumerate(top):
        add(n_, pn, pt, x0 + 2.54 * (i + 1), y0 + L, 270)
    for i, (n_, pn, pt) in enumerate(bottom):
        add(n_, pn, pt, x0 + 2.54 * (i + 1), y1 - L, 90)
    sx = [S("symbol"), f"room101:{name}", [S("pin_names"), [S("offset"), 1.016]], [S("in_bom"), S("yes")],
          [S("on_board"), S("yes")],
          [S("property"), "Reference", ref, [S("at"), x0, y0 + 1.27, 0], effects(justify="left bottom")],
          [S("property"), "Value", title or name, [S("at"), x0, y1 - 1.27, 0], effects(justify="left top")],
          [S("property"), "Footprint", "", [S("at"), 0, 0, 0], effects(hide=True)],
          [S("property"), "Datasheet", "", [S("at"), 0, 0, 0], effects(hide=True)],
          gfx, pinlist]
    return sx, pins


def power_symbol_clone(base, newname):
    """A power symbol (global net) with a new name, cloned from power:+5V-style base."""
    sx, _ = lib_symbol("power", base)
    sx = parse(dump_flat(sx))[0]
    sx[1] = f"room101:{newname}"
    for p in find_all(sx, "property"):
        if p[1] == "Value":
            p[2] = newname
        if p[1] == "ki_description":
            p[2] = f'Power symbol creates a global label with name "{newname}"'
    for sub in find_all(sx, "symbol"):
        sub[1] = sub[1].replace(base, newname, 1)
        for pin in find_all(sub, "pin"):
            find(pin, "name")[1] = newname
    return sx, pins_of(sx)


# ------------------------------------------------------------------ geometry
def xform(sym_at, rot, mirror_y, px, py):
    """Library point -> schematic point."""
    vx, vy = px, -py
    if mirror_y:
        vx = -vx
    r = math.radians(rot)
    c, s = round(math.cos(r)), round(math.sin(r))
    rx, ry = vx * c + vy * s, -vx * s + vy * c
    return (round(sym_at[0] + rx, 4), round(sym_at[1] + ry, 4))


def outward(rot, mirror_y, pin_angle):
    """Unit vector (screen) pointing from a pin's connection point away from the symbol body."""
    a = math.radians(pin_angle)
    vx, vy = math.cos(a), -math.sin(a)          # towards the body, screen coords
    if mirror_y:
        vx = -vx
    r = math.radians(rot)
    c, s = round(math.cos(r)), round(math.sin(r))
    rx, ry = vx * c + vy * s, -vx * s + vy * c
    return (-round(rx), -round(ry))
