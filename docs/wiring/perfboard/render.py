"""Draw the Room 101 perfboard layout (layout.py) as SVG: component side, and the solder side in three stages."""
from html import escape
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402

U = 20.0  # px per hole in the viewBox

BAND = {0: "#1d1d1d", 1: "#7b4a2a", 2: "#d32f2f", 3: "#f08a00", 4: "#f2d000", 5: "#1f9d3a", 6: "#2457d6",
        7: "#7c3aed", 8: "#8f8f8f", 9: "#f4f4f4", -1: "#c9a227", -2: "#c0c0c0"}
WIRE_COL = {"red": "#d32f2f", "orange": "#f08a00", "yellow": "#e8c21a", "purple": "#7c3aed", "green": "#16a34a",
            "blue": "#2563eb", "white": "#fafafa", "black": "#1d1d1d"}

# bow (top-view hole units) for wires that would lie on top of each other
BOW = {
    ((2, 2), (2, 7)): (-.42, 0), ((2, 7), (2, 14)): (-.42, 0),
    ((2, 4), (2, 9)): (-.72, 0), ((2, 9), (2, 15)): (-.72, 0),
    ((2, 5), (2, 10)): (-1.0, 0), ((2, 10), (2, 16)): (-1.0, 0),
    ((49, 26), (49, 31)): (.5, 0),
}


def bands(value):
    v = value.replace(" ", "").replace("Ω", "")
    mult = 1000 if v.endswith("k") else 1
    ohms = float(v.rstrip("k")) * mult
    exp = 0
    while ohms >= 1000:
        ohms /= 10
        exp += 1
    while ohms < 100:
        ohms *= 10
        exp -= 1
    d = f"{int(round(ohms)):03d}"
    return [BAND[int(c)] for c in d] + [BAND[exp], BAND[1]]


class View:
    def __init__(self, mirrored=False, ml=2.4, mr=2.4, mt=2.6, mb=2.2):
        self.m, self.ml, self.mr, self.mt, self.mb = mirrored, ml, mr, mt, mb
        self.w = (L.W + ml + mr) * U
        self.h = (L.H + mt + mb) * U

    def X(self, x):
        if self.m:
            x = L.W + 1 - x
        return (self.ml + x - .5) * U

    def Y(self, y):
        return (self.mt + y - .5) * U

    def rect(self, x0, y0, x1, y1):
        xa, xb = sorted((self.X(x0), self.X(x1)))
        return xa, self.Y(y0), xb - xa, self.Y(y1) - self.Y(y0)


def f(v):
    return f"{v:.1f}"


def board(v, out):
    x, y, w, h = v.rect(.5 - .55, .5 - .55, L.W + .5 + .55, L.H + .5 + .55)
    out.append(f'<rect class="pcb" x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="6"/>')
    # every 5th column/row: faint guide lines (the marks to draw on the real board)
    for c in range(5, L.W + 1, 5):
        out.append(f'<line class="guide" x1="{f(v.X(c))}" y1="{f(v.Y(.5))}" x2="{f(v.X(c))}" y2="{f(v.Y(L.H + .5))}"/>')
    for r in range(5, L.H + 1, 5):
        out.append(f'<line class="guide" x1="{f(v.X(.5))}" y1="{f(v.Y(r))}" x2="{f(v.X(L.W + .5))}" y2="{f(v.Y(r))}"/>')
    for c in range(1, L.W + 1):
        cls = "axb" if c % 5 == 0 or c == 1 else "ax"
        for yy in (-.25, L.H + 1.35):
            out.append(f'<text class="{cls}" x="{f(v.X(c))}" y="{f(v.Y(yy))}" text-anchor="middle">{c}</text>')
    for r in range(1, L.H + 1):
        cls = "axb" if r % 5 == 0 or r == 1 else "ax"
        name = L.row_name(r)
        left, right = v.X(.5) - .75 * U, v.X(L.W + .5) + .75 * U
        if v.m:
            left, right = v.X(L.W + .5) - .75 * U, v.X(.5) + .75 * U
        out.append(f'<text class="{cls}" x="{f(left)}" y="{f(v.Y(r) + 3)}" text-anchor="end">{name}</text>')
        out.append(f'<text class="{cls}" x="{f(right)}" y="{f(v.Y(r) + 3)}">{name}</text>')
    pid = "grid" + ("m" if v.m else "t") + str(len(out))
    gx, gy = v.X(1) - U / 2, v.Y(1) - U / 2
    if v.m:
        gx = v.X(L.W) - U / 2
    out.append(f'<pattern id="{pid}" x="{f(gx)}" y="{f(gy)}" width="{f(U)}" height="{f(U)}" patternUnits="userSpaceOnUse">'
               f'<circle class="pad" cx="{f(U / 2)}" cy="{f(U / 2)}" r="{f(.34 * U)}"/>'
               f'<circle class="hole" cx="{f(U / 2)}" cy="{f(U / 2)}" r="{f(.16 * U)}"/></pattern>')
    out.append(f'<rect x="{f(gx)}" y="{f(gy)}" width="{f(L.W * U)}" height="{f(L.H * U)}" fill="url(#{pid})"/>')


def text(v, x, y, s, cls="pt", anchor="middle", rot=None, dy=3.2):
    tx, ty = v.X(x), v.Y(y) + dy
    tr = f' transform="rotate({rot} {f(tx)} {f(ty)})"' if rot is not None else ""
    return f'<text class="{cls}" x="{f(tx)}" y="{f(ty)}" text-anchor="{anchor}"{tr}>{s}</text>'


def lead(v, a, b, out):
    out.append(f'<line class="lead" x1="{f(v.X(a[0]))}" y1="{f(v.Y(a[1]))}" x2="{f(v.X(b[0]))}" y2="{f(v.Y(b[1]))}"/>')


def solder(v, h, out, cls="joint"):
    out.append(f'<circle class="{cls}" cx="{f(v.X(h[0]))}" cy="{f(v.Y(h[1]))}" r="{f(.3 * U)}"/>')


RES_LABEL = {"R1": "right", "R3": "right", "R2": "left", "R4": "left", "R6": "below"}
PIN_LABEL_SIDE = {"P3": "left", "P4": "left", "P5": "left", "P6": "left", "P8": "left", "P9": "left", "P10": "left",
                  "P11": "left", "JP1": "right", "P7": "left", "X4": "right", "X1": "right", "X2": "left"}
GROUP_LABEL = {"P3": (3.05, "P3 · BME280"), "P4": (3.05, "P4 · BH1750"), "P5": (3.05, "P5 · OLED"),
               "P6": (3.05, "P6 · PIR"), "P8": (3.05, "P8 · RELAY"), "P9": (7.05, "P9 · LIGHT LED"),
               "P10": (7.05, "P10 · AC LED"), "P11": (7.05, "P11 · STATUS LED"), "P7": (52.05, "P7 · MQ-135")}


def draw_part(v, p, out):
    k, pins = p["kind"], p["pins"]
    hs = [h for _, h, _ in pins]
    b = L.body(p)
    if k == "res":
        (x1, y), (x2, _) = hs
        bx0, by0, bx1, by1 = b
        lo, hi = sorted((x1, x2))
        lead(v, (lo, y), (bx0, y), out)
        lead(v, (bx1, y), (hi, y), out)
        x, yy, w, h = v.rect(bx0, by0, bx1, by1)
        out.append(f'<rect class="resb" x="{f(x)}" y="{f(yy)}" width="{f(w)}" height="{f(h)}" rx="{f(h / 2)}"/>')
        cols = bands(p["value"])
        # bands read from the lead named "1"; first band nearest to it
        order = cols if x1 < x2 else cols
        for i, c in enumerate(order):
            frac = [.2, .34, .48, .62, .84][i]
            bx = bx0 + (bx1 - bx0) * (frac if x1 < x2 else 1 - frac)
            rx, ry, rw, rh = v.rect(bx - .07, by0, bx + .07, by1)
            out.append(f'<rect x="{f(rx)}" y="{f(ry)}" width="{f(rw)}" height="{f(rh)}" fill="{c}"/>')
        side = RES_LABEL.get(p["ref"], "leftblock")
        lab = f'<tspan class="ref">{p["ref"]}</tspan> {escape(p["value"])}'
        if side == "right":
            out.append(text(v, max(x1, x2) + .55, y, lab, "pt", "start"))
        elif side == "left":
            out.append(text(v, min(x1, x2) - .55, y, lab, "pt", "end"))
        elif side == "below":
            out.append(text(v, (x1 + x2) / 2, y + .82, lab, "pt", "middle"))
        else:
            out.append(text(v, min(x1, x2) - .55, y, lab, "pt", "end"))
    elif k == "diode":
        (kx, ky), (ax, ay) = hs  # K first
        bx0, by0, bx1, by1 = b
        vert = kx == ax
        if vert:
            lead(v, (kx, min(ky, ay)), (kx, by0), out)
            lead(v, (kx, by1), (kx, max(ky, ay)), out)
        else:
            lead(v, (min(kx, ax), ky), (bx0, ky), out)
            lead(v, (bx1, ky), (max(kx, ax), ky), out)
        x, yy, w, h = v.rect(bx0, by0, bx1, by1)
        out.append(f'<rect class="diob" x="{f(x)}" y="{f(yy)}" width="{f(w)}" height="{f(h)}" rx="2"/>')
        band = "#d9d9d9" if p["value"] == "1N5819" else "#a8a8a8"
        if vert:
            k0 = by0 if ky < ay else by1 - .32
            rx, ry, rw, rh = v.rect(bx0, k0 + .06, bx1, k0 + .26)
        else:
            k0 = bx0 if kx < ax else bx1 - .32
            rx, ry, rw, rh = v.rect(k0 + .06, by0, k0 + .26, by1)
        out.append(f'<rect x="{f(rx)}" y="{f(ry)}" width="{f(rw)}" height="{f(rh)}" fill="{band}"/>')
        lab = f'<tspan class="ref">{p["ref"]}</tspan> {p["value"]}'
        if vert:
            out.append(text(v, kx + .55, (ky + ay) / 2 - .35, f'<tspan class="ref">{p["ref"]}</tspan>', "pt", "start"))
            out.append(text(v, kx + .55, (ky + ay) / 2 + .35, p["value"], "pt", "start"))
        else:
            out.append(text(v, (kx + ax) / 2, ky + .95, lab, "pt", "middle"))
    elif k == "cap":
        (x1, y1), (x2, y2) = hs
        bx0, by0, bx1, by1 = b
        x, yy, w, h = v.rect(bx0, by0, bx1, by1)
        out.append(f'<rect class="cerb" x="{f(x)}" y="{f(yy)}" width="{f(w)}" height="{f(h)}" rx="{f(w / 2)}"/>')
        out.append(text(v, x1, (y1 + y2) / 2, "104", "tiny", "middle", rot=-90 if not v.m else 90, dy=2.4))
        out.append(text(v, x1 - .6, (y1 + y2) / 2 - .3, f'<tspan class="ref">{p["ref"]}</tspan>', "pt", "end"))
        out.append(text(v, x1 - .6, (y1 + y2) / 2 + .4, "100 nF", "pt", "end"))
    elif k == "ecap":
        cx = sum(h[0] for h in hs) / 2
        cy = sum(h[1] for h in hs) / 2
        neg = next(h for n, h, _ in pins if n == "−")
        r = 1.97 * U
        out.append(f'<circle class="ecb" cx="{f(v.X(cx))}" cy="{f(v.Y(cy))}" r="{f(r)}"/>')
        # stripe on the minus side: a band of the circle
        up = neg[1] < cy
        sy0 = v.Y(cy) - r if up else v.Y(cy) + r * .45
        sy1 = v.Y(cy) - r * .45 if up else v.Y(cy) + r
        cid = f'clip{p["ref"]}{"m" if v.m else "t"}'
        out.append(f'<clipPath id="{cid}"><circle cx="{f(v.X(cx))}" cy="{f(v.Y(cy))}" r="{f(r)}"/></clipPath>')
        out.append(f'<rect class="ecs" clip-path="url(#{cid})" x="{f(v.X(cx) - r)}" y="{f(sy0)}" width="{f(2 * r)}" '
                   f'height="{f(sy1 - sy0)}"/>')
        my = cy - 1.45 if up else cy + 1.45
        out.append(text(v, cx, my, "− − −", "ecm", "middle"))
        out.append(text(v, cx, cy - (-.2 if up else .45), f'{p["ref"]}', "ecl", "middle"))
        out.append(text(v, cx, cy + (.65 if up else .25), "470 µF", "ect", "middle"))
        pos = next(h for n, h, _ in pins if n == "+")
        out.append(text(v, pos[0] + .62, pos[1], "+", "plus", "middle", dy=4))
    elif k == "ptc":
        bx0, by0, bx1, by1 = b
        x, yy, w, h = v.rect(bx0, by0, bx1, by1)
        out.append(f'<rect class="ptcb" x="{f(x)}" y="{f(yy)}" width="{f(w)}" height="{f(h)}" rx="5"/>')
        cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        out.append(text(v, cx, cy, "F1 · 1.6 A", "ptcl", "middle", rot=-90, dy=2.6))
    elif k == "to92":
        bx0, by0, bx1, by1 = b
        xa, ya, w, h = v.rect(bx0, by0, bx1, by1)
        # rounded back towards the top, flat face at the bottom
        out.append(f'<path class="tob" d="M{f(xa)},{f(ya + h)} L{f(xa)},{f(ya + h * .45)} '
                   f'Q{f(xa)},{f(ya)} {f(xa + w / 2)},{f(ya)} Q{f(xa + w)},{f(ya)} {f(xa + w)},{f(ya + h * .45)} '
                   f'L{f(xa + w)},{f(ya + h)} Z"/>')
        for n, h_, _ in pins:
            out.append(text(v, h_[0], h_[1] + .1, n, "tol", "middle", dy=2.6))
        out.append(text(v, (hs[0][0] + hs[2][0]) / 2, hs[0][1] - 1.05, '<tspan class="ref">Q1</tspan> BC547B', "pt"))
        out.append(text(v, (hs[0][0] + hs[2][0]) / 2, hs[0][1] + 1.0, "flat face ↓", "tiny"))
    elif k == "screw":
        bx0, by0, bx1, by1 = b
        x, yy, w, h = v.rect(bx0, by0, bx1, by1)
        out.append(f'<rect class="tbb" x="{f(x)}" y="{f(yy)}" width="{f(w)}" height="{f(h)}" rx="3"/>')
        # wire entries on the bottom side
        for n, (px, py), _ in pins:
            ex, ey, ew, eh = v.rect(px - .55, by1 - .28, px + .55, by1)
            out.append(f'<rect class="tbe" x="{f(ex)}" y="{f(ey)}" width="{f(ew)}" height="{f(eh)}" rx="1.5"/>')
            out.append(f'<circle class="tbs" cx="{f(v.X(px))}" cy="{f(v.Y(py - .35))}" r="{f(.42 * U)}"/>')
            out.append(f'<line class="tbslot" x1="{f(v.X(px) - .3 * U)}" y1="{f(v.Y(py - .35) + .3 * U)}" '
                       f'x2="{f(v.X(px) + .3 * U)}" y2="{f(v.Y(py - .35) - .3 * U)}"/>')
            out.append(text(v, px, py + .55, n, "tbn", "middle"))
        out.append(text(v, (bx0 + bx1) / 2, by1 + .48, f'<tspan class="ref">{p["label"]}</tspan>', "pt", "middle"))
    elif k in ("mheader", "fheader"):
        bx0, by0, bx1, by1 = b
        x, yy, w, h = v.rect(bx0, by0, bx1, by1)
        if k == "fheader":
            out.append(f'<rect class="fh" x="{f(x)}" y="{f(yy)}" width="{f(w)}" height="{f(h)}" rx="2"/>')
            for _, (px, py), net in pins:
                sx, sy, sw, sh = v.rect(px - .19, py - .19, px + .19, py + .19)
                out.append(f'<rect class="fhh" x="{f(sx)}" y="{f(sy)}" width="{f(sw)}" height="{f(sh)}"/>')
        else:
            for _, (px, py), net in pins:
                sx, sy, sw, sh = v.rect(px - .46, py - .46, px + .46, py + .46)
                out.append(f'<rect class="mh" x="{f(sx)}" y="{f(sy)}" width="{f(sw)}" height="{f(sh)}" rx="2"/>')
                sx, sy, sw, sh = v.rect(px - .16, py - .16, px + .16, py + .16)
                out.append(f'<rect class="mhp" x="{f(sx)}" y="{f(sy)}" width="{f(sw)}" height="{f(sh)}"/>')
        side = PIN_LABEL_SIDE.get(p["ref"])
        horiz = len({h[1] for h in hs}) == 1 and len(hs) > 1
        for i, (n, (px, py), net) in enumerate(pins):
            cls = "pinl" if net else "pinu"
            if p["ref"] in ("X1", "X2"):
                n = ("GPIO" + n) if n.isdigit() else n
                n = f"{i + 1} · {n}" if side == "right" else f"{n} · {i + 1}"
            if p["ref"] == "JP1":
                n = {"1": "1 B", "2": "2 IN", "3": "3 A"}[n]
            if horiz:
                out.append(text(v, px, py - .78, n, cls, "middle", dy=2.6))
            elif side == "right":
                out.append(text(v, px + .62, py, n, cls, "start", dy=2.6))
            else:
                out.append(text(v, px - .62, py, n, cls, "end", dy=2.6))
        if p["ref"] in GROUP_LABEL:
            gx, lab = GROUP_LABEL[p["ref"]]
            gy = (hs[0][1] + hs[-1][1]) / 2
            out.append(text(v, gx, gy, f'<tspan class="ref">{lab.split(" · ")[0]}</tspan> {lab.split(" · ")[1]}', "grp",
                            "middle", rot=-90, dy=2.6))
        elif p["ref"] == "JP1":
            out.append(text(v, 7, 21.15, '<tspan class="ref">JP1</tspan> relay option', "pt", "start", dy=2.6))
            out.append(text(v, 5.6, 25.9, "cap 1–2: B, direct", "tiny", "start", dy=2.4))
            out.append(text(v, 5.6, 26.65, "cap 2–3: A, via Q1", "tiny", "start", dy=2.4))
        elif p["ref"] == "X4":
            out.append(text(v, 51, 22.85, '<tspan class="ref">X4</tspan> USB IN', "pt", "middle", dy=2.6))
        elif p["ref"] == "X3":
            pass
    elif k == "pads":
        for n, (px, py), net in pins:
            col = {"VIN+": "red", "VIN−": "black", "VOUT−": "black", "VOUT+": "orange"}[n]
            out.append(f'<circle class="u1p" cx="{f(v.X(px))}" cy="{f(v.Y(py))}" r="{f(.42 * U)}" '
                       f'stroke="{WIRE_COL[col]}"/>')
        out.append(text(v, 33.55, 21, "U1 VOUT+", "u1l", "end", dy=2.6))
        out.append(text(v, 32.5, 28.2, "U1 VOUT− · VIN−", "u1l", "middle", dy=2.6))
        out.append(text(v, 33.55, 31, "U1 VIN+", "u1l", "end", dy=2.6))


def overlays(v, out):
    for o in L.OVERLAYS:
        x, y, w, h = v.rect(o["x0"], o["y0"], o["x1"], o["y1"])
        out.append(f'<rect class="ovl" x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="8"/>')
    out.append(text(v, 25, 10.6, "U2 · ESP32-S3-DevKitC-1", "ovt", "middle"))
    out.append(text(v, 25, 11.5, "plugs into both sockets", "ovs", "middle"))
    out.append(text(v, 25, -.55, "▲ antenna end", "ovs", "middle"))
    out.append(text(v, 25, 24.45, "▼ USB-C ports", "ovs", "middle"))
    out.append(text(v, 40.5, 14.6, "U3 · INA219 module", "ovt", "middle"))
    out.append(text(v, 40.5, 15.5, "chip side up, on its socket", "ovs", "middle"))
    out.append(text(v, 54.6, 25.1, "USB-A plug", "ovs", "middle"))
    out.append(text(v, 54.6, 26.0, "→ bank USB 1", "ovs", "middle"))
    # the off-board boost module
    x, y, w, h = v.rect(31.2, 25.75, 38.3, 27.45)
    out.append(f'<rect class="note" x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="5"/>')
    out.append(text(v, 34.75, 26.2, "U1 MT3608 sits off the board", "ovs", "middle"))
    out.append(text(v, 34.75, 27.0, "4 wires into the ringed holes", "ovs", "middle"))


def top_view():
    v = View(False, ml=2.4, mr=6.6, mt=2.9, mb=2.2)
    out = []
    board(v, out)
    for p in L.PARTS:
        draw_part(v, p, out)
    overlays(v, out)
    return svg(v, out, "Component side, seen from above")


def ghost(v, out):
    """Faint outlines of the top-side parts, so the solder side can be matched to the parts above it."""
    for p in L.PARTS:
        b = L.body(p)
        if not b:
            continue
        x, y, w, h = v.rect(*b)
        out.append(f'<rect class="ghost" x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="3"/>')
        hs = [h_ for _, h_, _ in p["pins"]]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if p["ref"] in ("X1", "X2"):
            out.append(text(v, hs[0][0] + (1 if hs[0][0] == 20 else -1), 11.5, p["ref"] + (" · ESP32 J1" if p["ref"] == "X1" else " · ESP32 J3") + " socket",
                            "ghl", "middle", dy=2.4, rot=90 if v.m else -90))
        elif p["kind"] == "mheader":
            vert = len({h_[0] for h_ in hs}) == 1
            out.append(text(v, cx + (.0 if not vert else (-.95 if v.m else .95)), cy, p["ref"], "ghl", "middle", dy=2.4,
                            rot=-90 if vert else None))
        elif p["kind"] in ("res", "diode"):
            out.append(text(v, cx, cy, p["ref"], "ghl", "middle", dy=2.4))
        else:
            out.append(text(v, cx, cy, p["ref"], "ghl", "middle", dy=2.4))


def pin_joints(v, out):
    for pid, h, net, p, name in L.pins():
        cls = "joint" if net else "jointu"
        solder(v, h, out, cls)


def bare_svg(v, out, cls="bare"):
    for s in L.BARE:
        (x1, y1), (x2, y2) = s["a"], s["b"]
        out.append(f'<line class="{cls}" x1="{f(v.X(x1))}" y1="{f(v.Y(y1))}" x2="{f(v.X(x2))}" y2="{f(v.Y(y2))}"/>')


def wire_path(v, w):
    (x1, y1), (x2, y2) = w["a"], w["b"]
    key = (w["a"], w["b"])
    bx, by = BOW.get(key, (0, 0))
    if bx or by:
        mx, my = (x1 + x2) / 2 + bx * 2, (y1 + y2) / 2 + by * 2
        return (f'M{f(v.X(x1))},{f(v.Y(y1))} Q{f(v.X(mx))},{f(v.Y(my))} {f(v.X(x2))},{f(v.Y(y2))}',
                ((x1 + x2) / 2 + bx, (y1 + y2) / 2 + by))
    return f'M{f(v.X(x1))},{f(v.Y(y1))} L{f(v.X(x2))},{f(v.Y(y2))}', ((x1 + x2) / 2, (y1 + y2) / 2)


TAG_SHIFT = {  # move a number tag along its wire when two tags meet (fraction of the wire from end a)
    27: .25, 28: .5, 29: .75, 30: .2, 31: .4, 32: .7, 33: .5, 34: .25, 35: .85,
}


def wires_svg(v, out, groups, faded_groups=()):
    tags = []
    for i, w in enumerate(L.WIRES, 1):
        if w["group"] in faded_groups:
            d, _ = wire_path(v, w)
            out.append(f'<path class="wfade" d="{d}"/>')
    for i, w in enumerate(L.WIRES, 1):
        if w["group"] not in groups:
            continue
        d, mid = wire_path(v, w)
        out.append(f'<path class="wout" d="{d}"/>')
        out.append(f'<path class="win" d="{d}" stroke="{WIRE_COL[w["color"]]}"/>')
        for h in (w["a"], w["b"]):
            out.append(f'<circle class="wend" cx="{f(v.X(h[0]))}" cy="{f(v.Y(h[1]))}" r="{f(.2 * U)}" '
                       f'fill="{WIRE_COL[w["color"]]}"/>')
        fr = TAG_SHIFT.get(i)
        if fr is not None:
            (x1, y1), (x2, y2) = w["a"], w["b"]
            mid = (x1 + (x2 - x1) * fr, y1 + (y2 - y1) * fr)
        tags.append((i, mid, w["color"]))
    for i, (mx, my), col in tags:
        out.append(f'<rect class="wtag" x="{f(v.X(mx) - 8.5)}" y="{f(v.Y(my) - 6.5)}" width="17" height="13" rx="6.5" '
                   f'stroke="{WIRE_COL[col] if col != "white" else "#777"}"/>')
        out.append(f'<text class="wtagt" x="{f(v.X(mx))}" y="{f(v.Y(my) + 3.4)}" text-anchor="middle">{i}</text>')


def bottom_view(stage):
    v = View(True, ml=2.4, mr=2.4, mt=2.9, mb=2.2)
    out = []
    board(v, out)
    ghost(v, out)
    if stage == "bare":
        bare_svg(v, out)
        pin_joints(v, out)
        for s in L.BARE:
            if s["group"] == "rail" and s["note"]:
                (x1, y1), (x2, y2) = s["a"], s["b"]
                if y1 == y2:
                    out.append(text(v, (x1 + x2) / 2, y1 + .62, escape(s["note"]), "raill", "middle", dy=2.6))
                else:
                    out.append(text(v, x1 + (.62 if x1 == 4 else -.62), (y1 + y2) / 2, escape(s["note"]), "raill",
                                    "middle", rot=-90 if not v.m else 90, dy=2.6))
        title = "Solder side · stage A: bare wires"
    elif stage == "power":
        bare_svg(v, out, "barefade")
        pin_joints(v, out)
        wires_svg(v, out, ("power", "bus"))
        title = "Solder side · stage B: power, 12 V, 3V3 and I²C wires"
    elif stage == "all":
        bare_svg(v, out)
        pin_joints(v, out)
        wires_svg(v, out, ("power", "bus", "signal", "led"))
        title = "Solder side · everything"
    else:
        bare_svg(v, out, "barefade")
        pin_joints(v, out)
        wires_svg(v, out, ("signal", "led"), faded_groups=("power", "bus"))
        title = "Solder side · stage C: signal and LED wires"
    return svg(v, out, title)


def svg(v, out, title):
    return (f'<svg viewBox="0 0 {f(v.w)} {f(v.h)}" role="img" aria-label="{escape(title)}" '
            f'xmlns="http://www.w3.org/2000/svg" data-w="{f(v.w / U * 2.54)}">' + "".join(out) + "</svg>")


if __name__ == "__main__":
    import sys
    open(sys.argv[1], "w").write(top_view())
