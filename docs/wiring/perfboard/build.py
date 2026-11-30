"""Build the Room 101 solder-board page (HTML) and the 1:1 print templates from layout.py."""
import os
import sys
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as L  # noqa: E402
import render as R  # noqa: E402

# usage: python build.py [page.html css template.html]
# default: writes docs/wiring/room101-solder-board.html (standalone) and room101-solder-board-1to1.html
if len(sys.argv) == 1:
    import tempfile
    CSS = os.path.join(tempfile.gettempdir(), "room101-solder-board.css")
    with open(CSS, "w") as fh:
        fh.write(open(os.path.join(HERE, "wiring.css")).read() + open(os.path.join(HERE, "board.css")).read())
    OUT = (os.path.join(HERE, "..", "room101-solder-board.html"), CSS,
           os.path.join(HERE, "..", "room101-solder-board-1to1.html"))
    STANDALONE = True
    sys.argv = [sys.argv[0], OUT[0], OUT[1], OUT[2]]
else:
    STANDALONE = False

problems = L.check()
if problems:
    sys.exit("layout check failed:\n" + "\n".join(problems))

H = L.hole
NETS = L.net_of_holes()
PIN_AT = {h: (pid, net, p, name) for pid, h, net, p, name in L.pins()}
ON_BARE = {}
for i, s in enumerate(L.BARE, 1):
    for h in L.seg_holes(s["a"], s["b"]):
        ON_BARE.setdefault(h, i)

MODEL = {
    "res": "Yageo MFR-25FBF52 (1 %, ¼ W)", "D2": "1N4007", "D3": "1N5819", "C3": "KEMET C320C104K5R5TA",
    "C1": "Panasonic EEU-FR1E471", "C2": "Panasonic EEU-FR1E471", "F1": "Bourns MF-R160", "Q1": "onsemi BC547BG",
    "TB1": "KF301-2P (5.08 mm)", "TB2": "KF301-2P (5.08 mm)",
}
NETNAME = {"+5V": "+5 V", "+5V_ESP": "ESP32 5 V", "+3V3": "3V3", "12V": "12 V", "GND": "GND", "VBUS": "USB VBUS",
           "SHUNT": "INA219 VIN− / relay COM", "FAN+": "fan +", "RELAY_IN": "relay IN", "QB": "Q1 base",
           "QC": "Q1 collector", "G10": "GPIO10", "PIR": "GPIO4 / PIR", "AO": "MQ AO", "DO": "MQ DO",
           "AO_DIV": "GPIO1 (AO ÷)", "DO_DIV": "GPIO2 (DO ÷)", "SCL": "SCL", "SDA": "SDA",
           **{f"G{n}": f"GPIO{n}" for n in (5, 6, 7, 11, 12, 13, 14, 15, 16)}}
J1PIN = {i + 1: n for i, (n, _) in enumerate(L.J1)}
J3PIN = {i + 1: n for i, (n, _) in enumerate(L.J3)}


def what(h):
    if h in PIN_AT:
        pid, net, p, name = PIN_AT[h]
        if pid.startswith("X1."):
            n = int(pid.split(".")[1])
            g = J1PIN[n]
            return f"ESP32 J1-{n}" + (f" (GPIO{g})" if g.isdigit() else f" ({g})")
        if pid.startswith("X2."):
            n = int(pid.split(".")[1])
            g = J3PIN[n]
            return f"ESP32 J3-{n}" + (f" (GPIO{g})" if g.isdigit() else f" ({g})")
        if p["kind"] == "res":
            return f"{p['ref']} lead"
        if p["kind"] == "pads":
            return f"U1 {name} wire hole"
        if p["ref"] == "JP1":
            return f"JP1 pin {name}"
        return f"{p['ref']} {name}"
    if h in ON_BARE:
        s = L.BARE[ON_BARE[h] - 1]
        return f"on bare link {H(*s['a'])}–{H(*s['b'])}"
    return "empty"


def tr(cells, cls=None):
    c = f' class="{cls}"' if cls else ""
    return f"<tr{c}>" + "".join(f"<td>{x}</td>" for x in cells) + "</tr>"


def table(head, rows, cls=""):
    return (f'<div class="tbl {cls}"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) +
            "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>")


SW = {"red": "#d32f2f", "orange": "#f08a00", "yellow": "#e8c21a", "purple": "#7c3aed", "green": "#16a34a",
      "blue": "#2563eb", "white": "#fafafa", "black": "#1d1d1d"}


def swatch(c):
    return f'<span class="wsw" style="background:{SW[c]}"></span>{c}'


# ------------------------------------------------------------------ tables
STEP_NAME = {1: "1 · lowest parts", 2: "2 · Q1, F1", 4: "4 · male headers", 5: "5 · sockets", 6: "6 · tall parts",
             7: "7 · MT3608 wires"}
part_rows = []
order = sorted(L.PARTS, key=lambda p: (p["step"] or 9, p["ref"][0], int("".join(c for c in p["ref"] if c.isdigit()) or 0)))
for p in order:
    if p["ref"] in ("X1", "X2"):
        leads = f"pin 1 in {H(*p['pins'][0][1])} … pin 22 in {H(*p['pins'][-1][1])}"
    else:
        leads = " · ".join(f"{escape(n)} → <b>{H(*h)}</b>" for n, h, _ in p["pins"])
    model = MODEL.get(p["ref"], MODEL["res"] if p["kind"] == "res" else "")
    if model == p["value"]:
        model = ""
    val = escape(p["value"])
    desc = {"mheader": f"male header 1×{len(p['pins'])} · {val}", "fheader": f"{val} socket",
            "pads": "4 wire holes (module off the board)"}.get(p["kind"], val)
    part_rows.append(tr([STEP_NAME.get(p["step"], ""), f"<b>{p['label'] if p['ref'] in ('X1', 'X2') else p['ref']}</b>",
                         desc + (f'<div class="sub">{model}</div>' if model else ""), leads,
                         escape(p["note"])]))
PARTS_TABLE = table(["Step", "Ref", "Part", "Lead → hole", "Note"], part_rows, "parts")

bare_rows = []
for i, s in enumerate(L.BARE, 1):
    hs = L.seg_holes(s["a"], s["b"])
    net = NETS[hs[0]]
    bare_rows.append(tr([str(i), f"<b>{H(*s['a'])} – {H(*s['b'])}</b>", str(len(hs)), NETNAME.get(net, net),
                         escape(s["note"]) or ("to " + what(s["b"]) if s["b"] in PIN_AT else "")]))
BARE_TABLE = table(["#", "From – to", "Holes", "Net", "What"], bare_rows)

wire_rows = []
GROUP = {"power": "B", "bus": "B", "signal": "C", "led": "C"}
for i, w in enumerate(L.WIRES, 1):
    wire_rows.append(tr([str(i), GROUP[w["group"]], swatch(w["color"]), f"<b>{H(*w['a'])}</b> · {escape(what(w['a']))}",
                         f"<b>{H(*w['b'])}</b> · {escape(what(w['b']))}", f"{L.wire_len_mm(w)} mm",
                         escape(w["note"])]))
WIRE_TABLE = table(["#", "Stage", "Colour", "From", "To", "Cut", "Carries"], wire_rows)

CABLES = [
    ("U4 BME280 (GY-BME280)", "P3", "VIN · GND · SCL · SDA", "4 × Dupont female–female"),
    ("U5 BH1750 (GY-302)", "P4", "VCC · GND · SCL · SDA · ADDR", "5 × Dupont F–F (ADDR is grounded on the board)"),
    ("U6 OLED JMD0.96A-2", "P5", "GND · VCC · SCL · SDA", "4 × Dupont F–F"),
    ("U8 PIR HC-SR501", "P6", "VCC · OUT · GND", "3 × Dupont F–F"),
    ("K1 CW-020 relay", "P8", "IN · VCC · GND", "3 × Dupont F–F"),
    ("K1 CW-020 contacts", "TB1", "COM · NO (NC stays empty)", "2 wires, 22 AWG, screwed at both ends"),
    ("M1 12 V fan", "TB2", "red → + · black → −", "the fan's own leads"),
    ("U7 MQ-135", "P7", "VCC · GND · DO · AO", "4 × Dupont F–F"),
    ("LED1 HW-478 (light)", "P9", "R · G · B · −", "4 × Dupont F–F"),
    ("LED2 5 mm RGB (AC)", "P10", "R · − · G · B (− = longest leg)", "4 × Dupont F–F onto the legs, or solder + heat-shrink"),
    ("LED3 5 mm RGB (status)", "P11", "R · − · G · B (− = longest leg)", "as LED2"),
    ("U1 MT3608", "P1: AE33 · AC33 · AC32 · U34", "VIN+ · VIN− · VOUT− · VOUT+", "4 wires, 20 AWG, ≈ 10 cm"),
    ("J1 USB-A plug board", "X4 socket X51–AA51", "VCC · D− · D+ · GND", "plugs in; or a cut USB cable: red → X51, black → AA51"),
    ("U3 INA219 (CJMCU-219)", "X3 socket U38–U43", "VCC · GND · SCL · SDA · VIN− · VIN+", "plugs in"),
    ("U2 ESP32-S3-DevKitC-1", "X1 / X2 sockets", "all 44 pins", "plugs in, antenna at the top edge"),
]
CABLE_TABLE = table(["Module", "Board", "Pins, in order", "Cable"], [tr([a, f"<b>{b}</b>", c, d]) for a, b, c, d in CABLES])

# continuity lists, from the bare board alone (no ESP32, no modules plugged in: their internal ties do not count)
uf = L._UF()
for s_ in L.BARE:
    hs_ = L.seg_holes(s_["a"], s_["b"])
    for h_ in hs_:
        uf.union(hs_[0], h_)
for w_ in L.WIRES:
    uf.union(w_["a"], w_["b"])
groups = {}
for pid, h, net, p, name in L.pins():
    if net:
        groups.setdefault(net, {}).setdefault(uf.find(h), []).append(H(*h))


def hkey(s):
    r = s.rstrip("0123456789")
    return (len(r), r, int(s[len(r):]))


BEEP = []
LONE = []
for net in ["GND", "+5V", "+5V_ESP", "+3V3", "12V", "SCL", "SDA", "VBUS", "SHUNT", "FAN+", "G10", "QB", "QC",
            "RELAY_IN", "AO_DIV", "DO_DIV"]:
    for g in sorted(groups[net].values(), key=len, reverse=True):
        if len(g) == 1:
            LONE.append(f"{g[0]} ({NETNAME.get(net, net)})")
            continue
        hs = sorted(set(g), key=hkey)
        BEEP.append(tr([f"<b>{NETNAME.get(net, net)}</b>", str(len(hs)), " ".join(hs)]))
BEEP_TABLE = table(["Net", "Holes", "Every one of these beeps to every other"], BEEP, "beep")
LONE_NOTE = ", ".join(LONE)

power = {"+5V", "GND", "12V", "+3V3", "VBUS", "+5V_ESP"}
adj = []
for (x, y), n in sorted(NETS.items(), key=lambda t: (t[0][1], t[0][0])):
    for dx, dy in ((1, 0), (0, 1)):
        o = (x + dx, y + dy)
        if o in NETS and n in power and NETS.get(o) in power and NETS[o] != n:
            adj.append(tr([f"<b>{H(x, y)}</b> ({NETNAME[n]})", f"<b>{H(*o)}</b> ({NETNAME[NETS[o]]})",
                           escape(what((x, y))) + " / " + escape(what(o))]))
ADJ_TABLE = table(["Pad", "Next pad", "Where"], adj)

NOBEEP = [("+5 V rail (AE6)", "GND rail (AC6)"), ("3V3 (A20)", "GND (V20)"), ("ESP32 5V (U20)", "GND (V20)"),
          ("12 V (W34)", "GND (Y34)"), ("USB VCC (X51)", "USB GND (AA51)"), ("+5 V rail (AE6)", "3V3 (A20)"),
          ("12 V (W34)", "+5 V rail (AE34)"), ("SCL (L20)", "SDA (O20)")]
NOBEEP_TABLE = table(["Probe 1", "Probe 2", "Expect"], [tr([a, b, "no beep; above 1 kΩ once C1/C2 have charged from the meter"])
                                                         for a, b in NOBEEP])

EXTRA = [
    ("Perfboard, pad per hole, 2.54 mm, at least 52 × 32 holes", "1", "9 × 15 cm double-sided FR-4 prototype board"),
    ("Male pin header 1 × 40, 2.54 mm, straight (break into 4,5,4,3,3,4,4,4,4,3)", "1", "38 pins used"),
    ("Female socket 1 × 22, 2.54 mm", "2", "ESP32 (already in the main list)"),
    ("Female socket 1 × 6, 2.54 mm", "1", "INA219 module"),
    ("Female socket 1 × 4, 2.54 mm", "1", "USB-A plug board"),
    ("Jumper cap 2.54 mm", "1", "JP1 relay option"),
    ("Tinned copper wire 0.6–0.8 mm (22–20 AWG), bare", "≈ 1.5 m", f"{len(L.BARE)} bare links, rails"),
    ("Solid-core hook-up wire 22 AWG: red, orange, yellow, purple, green, blue, white", "≈ 2 m total", f"{len(L.WIRES)} wires (cut list in section 5)"),
    ("Stranded wire 20 AWG red / black / orange", "≈ 40 cm", "MT3608 (4 wires), relay contacts"),
    ("Dupont jumper wires female–female, 20 cm", "≈ 35", "module cables"),
    ("M3 nylon standoffs 10 mm + screws", "4", "board corners (drill 3.2 mm at A1/A52/AF1/AF52 corners)"),
    ("Double-sided foam tape", "—", "MT3608 next to the board"),
]
EXTRA_TABLE = table(["Item", "Qty", "For"], [tr([a, b, c]) for a, b, c in EXTRA])

TOP = R.top_view()
BA = R.bottom_view("bare")
BB = R.bottom_view("power")
BC = R.bottom_view("signal")

page = f"""<title>Room 101 Solder Board</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap">
<style>{open(sys.argv[2]).read()}</style>
<div class="wrap">
<header>
  <div class="eyebrow">Room 101 · hardware rev F · perfboard layout</div>
  <h1>Room 101 solder board</h1>
  <p class="lead">One 9 × 15 cm perfboard carries the ESP32, every resistor, diode, capacitor and the relay driver. Each module plugs
  in through a socket or a 2.54 mm header, so any module can be swapped without desoldering. Same circuit as the
  <i>Room 101 Final Circuit</i> page (rev F, CW-020 relay, power bank), same pins as firmware <span class="mono">room101-2026.11.30</span>.</p>
</header>

<div class="facts">
  <div><b>52 × 32</b><span>holes used</span></div>
  <div><b>{len(L.PARTS)}</b><span>parts and sockets</span></div>
  <div><b>{len(L.BARE)}</b><span>bare links</span></div>
  <div><b>{len(L.WIRES)}</b><span>insulated wires</span></div>
  <div><b>{len(L.EXPECTED)} nets</b><span>checked: 0 open, 0 short</span></div>
</div>

<div class="warn"><strong>What "checked" means here.</strong><div>The layout is data in <span class="mono">layout.py</span>. A script
  joins every lead, bare link and wire, and compares the result with the rev F netlist. Every net is in one piece, no
  two nets touch, no hole holds two leads, and no two part bodies overlap. The same script was made to fail on
  purpose: an open, a short and an overlap were each caught. It checks the drawing, not your soldering. Section 6
  checks the real board.</div></div>

<section class="sec">
<h2>1 · Read the coordinates first</h2>
<div class="grid2">
<div class="card"><ul>
<li>Rows are letters <b>A … Z, AA … AF</b> from the top edge. Columns are numbers <b>1 … 52</b> from the left, seen from the component side.</li>
<li>A hole is row + column: <b>U38</b> is row U, column 38. The board's top edge is where the ESP32 antenna points.</li>
<li>Before soldering, mark every 5th row and column with a fine marker on <b>both</b> sides. The drawings show the same
lines in a darker shade.</li>
<li>Turning the board over to the solder side flips left and right; the top edge stays at the top. On the solder-side
drawings, column 52 is on the left.</li>
</ul></div>
<div class="card"><ul>
<li><b>Bare link</b> (grey): tinned copper wire flat on the pads. It joins <i>every</i> hole it passes, so a bare link never
crosses a hole of another net. Solder it at each lead it touches and at both ends.</li>
<li><b>Insulated wire</b> (coloured): joins only its two ends. Strip 3 mm, push it through or lay it on the pad, and solder it to
the lead or to the bare link at that hole.</li>
<li>Colours: <span class="wsw" style="background:#d32f2f"></span>5 V · <span class="wsw" style="background:#f08a00"></span>12 V ·
<span class="wsw" style="background:#e8c21a"></span>3V3 · <span class="wsw" style="background:#7c3aed"></span>SCL ·
<span class="wsw" style="background:#16a34a"></span>SDA · <span class="wsw" style="background:#2563eb"></span>signals ·
<span class="wsw" style="background:#fafafa"></span>LEDs. GND is all bare.</li>
</ul></div>
</div>
</section>

<section class="sec">
<h2>2 · Component side: where every part goes</h2>
<figure class="fig board">{TOP}<figcaption class="cap">Seen from above. Dashed outlines: modules that plug in (ESP32, INA219, USB plug board).
Ringed holes AE33, AC33, AC32 and U34 take the MT3608's four wires. The resistor colour bands are drawn as they are on the part.</figcaption></figure>
</section>

<section class="sec">
<h2>3 · Solder side, in three stages</h2>
<p class="lead">Do the stages in order: A after the low parts are in, B and C after every part and socket is soldered.
Faint outlines show the parts on the other side, mirrored.</p>
<figure class="fig board">{BA}<figcaption class="cap">Stage A: the bare links. Rails: GND along row AC, +5 V along row AE. GND buses run down
column 4 (left) and column 39 (right). Dots are solder joints on the part leads.</figcaption></figure>
<figure class="fig board">{BB}<figcaption class="cap">Stage B: power, 12 V, 3V3 and I²C wires (1–19). The numbers match the wire list
in section 5. Wires 2–5 cross the GND rail to reach the +5 V rail, so they must be insulated.</figcaption></figure>
<figure class="fig board">{BC}<figcaption class="cap">Stage C: signal and LED wires (20–35). Stage B wires are shown faded.</figcaption></figure>
</section>

<section class="sec">
<h2>4 · Build order</h2>
<div class="grid2">
<div class="card"><ol>
<li><b>Mark the board</b> (section 1). Drill the four corner holes for M3 standoffs if you use them.</li>
<li><b>Lowest parts first</b> (step 1): the 15 resistors (colour bands in the main page), D2 and D3 (band = cathode, see the
drawing), C3. Bend each lead flat towards its bare link on the solder side and cut it to length. The bent lead can be the
bare link: R9's right lead bent from E18 to E20, for example.</li>
<li><b>Q1 and F1</b> (step 2). Q1's flat face points to the bottom edge, legs C·B·E in X10·X11·X12. Keep Q1 3–4 mm above the
board.</li>
<li><b>Stage A bare links</b> (section 3, list in section 5): rails AC and AE first, then the buses, then the short links.
Check each one with the meter as you go.</li>
<li><b>Male headers</b> (step 4): P3–P11, P7 and JP1, long pins up. Tack one pin, check it is square, then solder the rest.</li>
<li><b>Sockets</b> (step 5): plug both 1×22 sockets <b>onto the ESP32</b> first, put the ESP32 with its sockets into columns
20 and 30 (rows A–V), and solder the sockets with the ESP32 in place. They are then exactly 25.4 mm apart (10 holes). Then the
1×6 INA219 socket (U38–U43) and the 1×4 USB socket (X51–AA51). Take the ESP32 out again before step 7.</li>
<li><b>Tall parts</b> (step 6): TB1, TB2 (wire openings towards the bottom edge), C1 and C2. Check the stripe: C1's stripe
(−) faces the top (AC41), C2's stripe faces the bottom (Y34).</li>
</ol></div>
<div class="card"><ol start="8">
<li><b>Stage B and C wires</b> (section 5). Cut each wire to the length in the list, strip 3 mm at both ends, route it
flat, and keep wires off the screw-terminal and USB pads.</li>
<li><b>Continuity test</b> with nothing plugged in (section 6). Fix every unexpected beep before going on.</li>
<li><b>Set the MT3608 on the bench</b> (step 7): connect only its VIN+ and VIN− to 5 V, then turn the screw until VOUT reads
<b>12.0 V</b>. A new module can come set much higher, and C2 is rated 25 V. Only then solder its four wires into AE33 (VIN+),
AC33 (VIN−), AC32 (VOUT−) and U34 (VOUT+). Stick it next to the board with foam tape.</li>
<li><b>First power</b> with no modules plugged in (section 6).</li>
<li><b>Plug in</b> the ESP32, then one module at a time, and check each one in the serial log (section 6).</li>
<li><b>Relay option</b>: run the relay test with JP1 (section 6), then set the jumper cap.</li>
</ol></div>
</div>
</section>

<section class="sec">
<h2>5 · Lists: every lead, link and wire</h2>
<h3>Parts: lead → hole</h3>
{PARTS_TABLE}
<h3>Bare links (stage A)</h3>
{BARE_TABLE}
<h3>Insulated wires (stages B and C)</h3>
<p class="small">Cut = straight-line run plus 20 mm, rounded to 10 mm. Lay the wires flat; a longer route is fine.</p>
{WIRE_TABLE}
<h3>Cables from the modules to the board</h3>
{CABLE_TABLE}
</section>

<section class="sec">
<h2>6 · Test the board</h2>
<div class="grid2">
<div class="card"><h3>Before any power: continuity</h3><ol>
<li>No modules, no ESP32, no USB. Meter on the beep range.</li>
<li>For each net in the table below, put one probe on the first hole and touch every other hole. Every one must beep.</li>
<li>Then the "must not beep" pairs. C1 and C2 make the meter beep for a moment and then stop. That is normal; a steady beep is a short.</li>
<li>Last, the neighbour pads below: power next to ground. A solder bridge here is the most likely fault.</li>
</ol></div>
<div class="card"><h3>Power up in stages</h3><ol>
<li><b>Board only.</b> Plug the USB plug board into X4 and the bank's USB 1. Measure AE (any hole) to AC: <b>4.9–5.2 V</b>.
U20 (ESP32 5V) to V20: about 0.1–0.4 V lower (D3).</li>
<li><b>12 V.</b> W34 to Y34: <b>12.0 V</b> (the MT3608 setting). TB1 COM to GND: 12 V once the INA219 is plugged in.</li>
<li><b>ESP32.</b> Unplug the bank, plug the ESP32 in (antenna to the top edge), power again. A20 to V20: <b>3.3 V</b>.
Open the serial monitor at 115200 baud: the banner shows firmware <span class="mono">room101-2026.11.30</span>.</li>
<li><b>Modules one at a time</b>, unpowered each time. The serial log prints <span class="mono">BME280: connected</span>,
<span class="mono">BH1750</span>, <span class="mono">INA219</span>, <span class="mono">OLED</span>. Type <b>I</b> to scan the bus:
0x23 BH1750, 0x3C OLED, 0x40 INA219, 0x76 BME280.</li>
<li><b>LEDs.</b> Type <b>R</b>, <b>G</b>, <b>B</b>, <b>W</b>, <b>K</b> in the serial monitor: the light LED follows. <b>D</b> runs the channel diagnostic.</li>
</ol></div>
</div>
<div class="card"><h3>Relay test with JP1</h3>
<p>The CW-020 never clicked in the earlier test, so its input type is still unknown. JP1 settles it on the board:</p>
<ol>
<li>No cap on JP1. Relay cable on P8, ESP32 plugged in, board powered.</li>
<li>Touch a jumper wire from <b>JP1 pin 2</b> (W7) to GND (any AC hole). Click → the module switches on LOW: put the cap on
<b>2–3</b> (option A, through Q1).</li>
<li>No click: touch JP1 pin 2 to 3V3 (A20). Click → it switches on HIGH: cap on <b>1–2</b> (option B, direct).</li>
<li>Neither clicks: measure the module's VCC–GND (P8 W2–X2) = 5 V; if 5 V is there, the module is faulty.</li>
<li>Type <b>1</b> in the serial monitor: the relay clicks and the fan runs. Type <b>0</b>: it stops. The fan must be on <b>NO</b>, not NC.</li>
</ol>
<p class="small">The firmware drives GPIO10 HIGH for fan on in both options, so no reflash is needed.</p></div>
<h3>Every net, hole by hole</h3>
{BEEP_TABLE}
<p class="small">Not in the list: {LONE_NOTE}. Nothing on the board connects to it; the ESP32 ties it to the other pins of its net when plugged in.</p>
<div class="grid2">
<div><h3>Must not beep</h3>{NOBEEP_TABLE}</div>
<div><h3>Power next to ground: check for bridges</h3>{ADJ_TABLE}</div>
</div>
</section>

<section class="sec">
<h2>7 · Extra parts for the board</h2>
<p class="lead">On top of the parts list in the main circuit page (resistors, diodes, capacitors, Q1, F1, modules).</p>
{EXTRA_TABLE}
</section>

<p class="small">Generated from <span class="mono">docs/wiring/perfboard/layout.py</span> by <span class="mono">build.py</span>. The PDF
copy has the component side and the mirrored solder side at 1:1 on its last pages, to print and lay on the board.</p>
</div>
"""
if STANDALONE:
    page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            + page.replace("<div class=\"wrap\">", "</head>\n<body>\n<div class=\"wrap\">", 1) + "\n</body>\n</html>\n")
open(sys.argv[1], "w").write(page)

# 1:1 templates: SVG width in mm
def mm(svg):
    w = float(svg.split('data-w="')[1].split('"')[0])
    return svg.replace("<svg ", f'<svg width="{w:.1f}mm" ', 1)


tpl = f"""<!doctype html><meta charset="utf-8"><title>Room 101 solder board 1:1</title>
<style>{open(sys.argv[2]).read()}
@page {{ size: A4 landscape; margin: 8mm }} body{{background:#fff}} .pg{{page-break-after:always;padding:2mm}}
.pg h2{{font:600 13px var(--sans);margin:0 0 2mm}} .pg p{{font:12px var(--sans);margin:2mm 0}}</style>
<div class="pg"><h2>Room 101 solder board · component side · 1:1 (hole pitch 2.54 mm)</h2>{mm(TOP)}
<p>Check the scale: columns 1 to 51 must measure 127.0 mm.</p></div>
<div class="pg"><h2>Room 101 solder board · solder side, mirrored · stage A bare links · 1:1</h2>{mm(BA)}</div>
<div class="pg"><h2>Room 101 solder board · solder side, mirrored · all links and wires · 1:1</h2>{mm(R.bottom_view("all"))}</div>"""
open(sys.argv[3], "w").write(tpl)
print("ok", len(page) // 1024, "KB")
