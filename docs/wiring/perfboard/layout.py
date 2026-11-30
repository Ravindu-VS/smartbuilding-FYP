"""
Room 101 carrier board, rev F: perfboard layout as data, plus a checker.

Grid: 2.54 mm pad-per-hole perfboard. x = column 1..52 (left to right, seen from the component side, ESP32 antenna
at the top edge), y = row 1..32 (top to bottom). A hole is named row letter(s) + column: "U38" = row 21, column 38.

PARTS     every lead of every top-side part: name, hole, schematic net
BARE      bare tinned wire on the solder side, straight: it touches EVERY hole on its path
WIRES     insulated wire on the solder side: touches only its two end holes
INTERNAL  pins that a module already connects inside itself (ESP32 GND pins, 3V3 pins; MT3608 IN-/OUT-)

check() proves, by union-find over holes, that the board connects exactly the schematic netlist (EXPECTED):
every net in one piece, no two nets joined, no hole with two leads, no bare wire through a foreign pin,
no two top-side bodies overlapping, at most two wire ends per pad.
"""
from collections import defaultdict

W, H = 52, 32


def hole(x, y):
    r = y - 1
    row = chr(65 + r) if r < 26 else "A" + chr(65 + r - 26)
    return f"{row}{x}"


def row_name(y):
    return hole(1, y)[:-1]


PARTS = []


def part(ref, kind, value, pins, label=None, note="", step=None):
    PARTS.append(dict(ref=ref, kind=kind, value=value, pins=pins, label=label or ref, note=note, step=step))


def vpins(x, y0, names_nets):
    return [(n, (x, y0 + i), net) for i, (n, net) in enumerate(names_nets)]


def hpins(x0, y, names_nets):
    return [(n, (x0 + i, y), net) for i, (n, net) in enumerate(names_nets)]


# ---------------------------------------------------------------- ESP32-S3-DevKitC-1 v1.0 (U2) on two 1x22 sockets
J1 = [("3V3", "+3V3"), ("3V3", "+3V3"), ("RST", None), ("4", "PIR"), ("5", "G5"), ("6", "G6"), ("7", "G7"),
      ("15", "G15"), ("16", "G16"), ("17", None), ("18", None), ("8", "SCL"), ("3", None), ("46", None),
      ("9", "SDA"), ("10", "G10"), ("11", "G11"), ("12", "G12"), ("13", "G13"), ("14", "G14"), ("5V", "+5V_ESP"),
      ("G", "GND")]
J3 = [("G", "GND"), ("TX", None), ("RX", None), ("1", "AO_DIV"), ("2", "DO_DIV"), ("42", None), ("41", None),
      ("40", None), ("39", None), ("38", None), ("37", None), ("36", None), ("35", None), ("0", None), ("45", None),
      ("48", None), ("47", None), ("21", None), ("20", None), ("19", None), ("G", "GND"), ("G", "GND")]
part("X1", "fheader", "1×22 female", vpins(20, 1, J1), "X1 · ESP32 J1", "ESP32 left socket, pin 1 (3V3) in A20", 5)
part("X2", "fheader", "1×22 female", vpins(30, 1, J3), "X2 · ESP32 J3", "ESP32 right socket, pin 1 (GND) in A30", 5)

# ---------------------------------------------------------------- module connectors, left edge (male pins + Dupont)
part("P3", "mheader", "BME280", vpins(2, 2, [("VIN", "+3V3"), ("GND", "GND"), ("SCL", "SCL"), ("SDA", "SDA")]), step=4)
part("P4", "mheader", "BH1750", vpins(2, 7, [("VCC", "+3V3"), ("GND", "GND"), ("SCL", "SCL"), ("SDA", "SDA"),
                                             ("ADDR", "GND")]), step=4)
part("P5", "mheader", "OLED", vpins(2, 13, [("GND", "GND"), ("VCC", "+3V3"), ("SCL", "SCL"), ("SDA", "SDA")]), step=4)
part("P6", "mheader", "PIR", vpins(2, 18, [("VCC", "+5V"), ("OUT", "PIR"), ("GND", "GND")]), step=4)
part("P8", "mheader", "RELAY", vpins(2, 22, [("IN", "RELAY_IN"), ("VCC", "+5V"), ("GND", "GND")]), step=4)
part("P9", "mheader", "LIGHT LED", vpins(6, 2, [("R", "LR"), ("G", "LG"), ("B", "LB"), ("−", "GND")]), step=4)
part("P10", "mheader", "AC LED", vpins(6, 7, [("R", "AR"), ("−", "GND"), ("G", "AG"), ("B", "AB")]), step=4)
part("P11", "mheader", "STATUS LED", vpins(6, 12, [("R", "SR"), ("−", "GND"), ("G", "SG"), ("B", "SB")]), step=4)
part("JP1", "mheader", "relay option", vpins(7, 22, [("1", "G10"), ("2", "RELAY_IN"), ("3", "QC")]), step=4,
     note="jumper cap on 1–2 = option B (GPIO10 straight to IN); on 2–3 = option A (through Q1)")
part("P7", "mheader", "MQ-135", vpins(51, 2, [("VCC", "+5V"), ("GND", "GND"), ("DO", "DO"), ("AO", "AO")]), step=4)


# ---------------------------------------------------------------- resistors (all horizontal, 4 holes apart = 10.16 mm)
def res(ref, val, y, x1, x2, n1, n2):
    part(ref, "res", val, [("1", (x1, y), n1), ("2", (x2, y), n2)], step=1)


res("R9", "68 Ω", 5, 14, 18, "LB", "G5")
res("R7", "150 Ω", 6, 14, 18, "LR", "G6")
res("R8", "68 Ω", 7, 14, 18, "LG", "G7")
res("R14", "68 Ω", 8, 14, 18, "SG", "G15")
res("R15", "68 Ω", 9, 14, 18, "SB", "G16")
res("R5", "1 kΩ", 16, 14, 18, "QB", "G10")
res("R10", "150 Ω", 17, 14, 18, "AR", "G11")
res("R11", "68 Ω", 18, 14, 18, "AG", "G12")
res("R12", "68 Ω", 19, 14, 18, "AB", "G13")
res("R13", "150 Ω", 20, 14, 18, "SR", "G14")
res("R6", "10 kΩ", 26, 11, 15, "QB", "GND")
res("R1", "10 kΩ", 5, 47, 43, "AO", "AO_DIV")
res("R2", "15 kΩ", 6, 43, 39, "AO_DIV", "GND")
res("R3", "10 kΩ", 8, 47, 43, "DO", "DO_DIV")
res("R4", "22 kΩ", 9, 43, 39, "DO_DIV", "GND")

# ---------------------------------------------------------------- relay driver, ESP32 5 V feed
part("Q1", "to92", "BC547B", [("C", (10, 24), "QC"), ("B", (11, 24), "QB"), ("E", (12, 24), "GND")], step=2,
     note="flat face towards the bottom edge; legs C · B · E from left to right")
part("D3", "diode", "1N5819", [("K", (17, 27), "+5V_ESP"), ("A", (17, 31), "+5V")], step=1,
     note="band (cathode) at the top, in AA17")
part("C3", "cap", "100 nF", [("1", (18, 21), "+5V_ESP"), ("2", (18, 23), "GND")], step=1)

# ---------------------------------------------------------------- power entry, 12 V branch (bottom right)
part("X4", "fheader", "1×4 female", vpins(51, 24, [("VCC", "VBUS"), ("D−", None), ("D+", None), ("GND", "GND")]),
     "X4 · USB IN", "USB-A plug board: its VCC pin in X51, plug pointing off the right edge", 5)
part("F1", "ptc", "MF-R160", [("1", (49, 24), "VBUS"), ("2", (49, 26), "+5V")], step=2)
part("C1", "ecap", "470 µF 25 V", [("−", (41, 29), "GND"), ("+", (41, 31), "+5V")], step=6,
     note="stripe (−) towards the top: − in AC41, + in AE41")
part("C2", "ecap", "470 µF 25 V", [("+", (34, 23), "12V"), ("−", (34, 25), "GND")], step=6,
     note="stripe (−) towards the bottom: + in W34, − in Y34")
part("X3", "fheader", "1×6 female", hpins(38, 21, [("VCC", "+3V3"), ("GND", "GND"), ("SCL", "SCL"), ("SDA", "SDA"),
                                                  ("VIN−", "SHUNT"), ("VIN+", "12V")]),
     "X3 · INA219", "INA219 module: VCC in U38 … VIN+ in U43, module body over the board towards the top", 5)
part("TB1", "screw", "KF301-2P", [("COM", (40, 24), "SHUNT"), ("NO", (42, 24), "FAN+")], "TB1 · RELAY",
     "two wires to the CW-020's screws: COM and NO", 6)
part("TB2", "screw", "KF301-2P", [("+", (45, 24), "FAN+"), ("−", (47, 24), "GND")], "TB2 · FAN",
     "fan red → +, black → −", 6)
part("D2", "diode", "1N4007", [("K", (43, 27), "FAN+"), ("A", (47, 27), "GND")], step=1,
     note="band (cathode) on the left, in AA43")
# MT3608 boost module: off the board on 4 wires; these are the holes its wires go into (from the top side)
part("P1", "pads", "MT3608", [("VIN+", (33, 31), "+5V"), ("VIN−", (33, 29), "GND"), ("VOUT−", (32, 29), "GND"),
                              ("VOUT+", (34, 21), "12V")], "P1 · MT3608 wires",
     "set 12.0 V on the bench first; then 4 wires (red VIN+, black VIN−, black VOUT−, orange VOUT+)", 7)

INTERNAL = [  # tied inside the modules
    ("X1.1", "X1.2"), ("X1.22", "X2.1"), ("X1.22", "X2.21"), ("X1.22", "X2.22"),
    ("P1.VIN−", "P1.VOUT−"),
]

# ---------------------------------------------------------------- plugged-in modules: outlines above the board
OVERLAYS = [
    dict(ref="U2", label="ESP32-S3-DevKitC-1", x0=19.45, x1=30.55, y0=-1.2, y1=25.2,
         note="antenna past the top edge, USB-C ports at the bottom end"),
    dict(ref="U3m", label="INA219 module", x0=35.6, x1=45.4, y0=12.4, y1=21.6, note="raised on its socket"),
    dict(ref="J1m", label="USB-A plug board", x0=50.4, x1=56.5, y0=23.2, y1=27.8, note="plug points right"),
]

# ---------------------------------------------------------------- solder side
BARE, WIRES = [], []


def bare(a, b, group, note=""):
    BARE.append(dict(a=a, b=b, group=group, note=note))


def wire(a, b, color, group, note=""):
    WIRES.append(dict(a=a, b=b, color=color, group=group, note=note))


# rails and ground buses
bare((4, 29), (51, 29), "rail", "GND rail (row AC)")
bare((6, 31), (49, 31), "rail", "+5 V rail (row AE)")
bare((4, 2), (4, 29), "rail", "left GND bus (column 4)")
bare((39, 3), (39, 29), "rail", "right GND bus (column 39)")
bare((39, 3), (51, 3), "rail", "MQ-135 GND to the right bus (row C)")
# connector GND pins to the left bus
for y in (3, 8, 11, 13, 20, 24):
    bare((2, y), (4, y), "link")
for y in (5, 8, 13):
    bare((6, y), (4, y), "link")
# resistor leads to the ESP32 pin on the same row
for y in (5, 6, 7, 8, 9, 16, 17, 18, 19, 20):
    bare((18, y), (20, y), "link")
bare((18, 21), (20, 21), "link", "C3 to 5V (J1-21)")
bare((20, 1), (20, 2), "link", "3V3 pins J1-1 and J1-2 together")
bare((19, 12), (20, 12), "link", "SCL stub")
bare((19, 15), (20, 15), "link", "SDA stub")
# ground drops to the rail
bare((20, 22), (20, 29), "link", "ESP32 GND (J1-22)")
bare((30, 21), (30, 29), "link", "ESP32 GND (J3-21, J3-22)")
bare((18, 23), (20, 23), "link", "C3 to GND")
bare((12, 24), (12, 29), "link", "Q1 emitter to GND")
bare((15, 26), (15, 29), "link", "R6 to GND")
# relay driver
bare((11, 24), (11, 26), "link", "Q1 base to R6")
bare((7, 24), (10, 24), "link", "JP1-3 to Q1 collector")
# MQ-135 dividers
bare((51, 5), (47, 5), "link", "AO to R1")
bare((43, 5), (43, 6), "link", "R1–R2 junction")
bare((43, 8), (43, 9), "link", "R3–R4 junction")
# power entry
bare((51, 24), (49, 24), "link", "USB VCC to F1")
bare((51, 27), (51, 29), "link", "USB GND to the GND rail")
# 12 V branch
bare((34, 21), (34, 23), "link", "MT3608 VOUT+ to C2 +")
bare((34, 25), (34, 29), "link", "C2 − to GND")
bare((42, 24), (45, 24), "link", "TB1 NO to TB2 +")
bare((43, 24), (43, 27), "link", "fan + to D2 cathode")
bare((47, 24), (47, 29), "link", "TB2 −, D2 anode to GND")

# insulated wires: group = build stage
wire((19, 21), (17, 27), "red", "power", "C3 / ESP32 5V ← D3 cathode")
wire((2, 18), (7, 31), "red", "power", "PIR VCC ← +5 V rail")
wire((2, 23), (6, 31), "red", "power", "relay VCC ← +5 V rail")
wire((49, 26), (49, 31), "red", "power", "F1 → +5 V rail")
wire((51, 2), (48, 31), "red", "power", "MQ-135 VCC ← +5 V rail")
wire((34, 22), (43, 21), "orange", "power", "12 V (C2 +) → INA219 VIN+")
wire((42, 21), (40, 24), "orange", "power", "INA219 VIN− → TB1 COM")
wire((20, 1), (2, 2), "yellow", "bus", "3V3 (J1-1) → BME280 VIN")
wire((2, 2), (2, 7), "yellow", "bus", "3V3 → BH1750 VCC")
wire((2, 7), (2, 14), "yellow", "bus", "3V3 → OLED VCC")
wire((20, 2), (38, 21), "yellow", "bus", "3V3 (J1-2) → INA219 VCC")
wire((19, 12), (2, 4), "purple", "bus", "SCL → BME280")
wire((2, 4), (2, 9), "purple", "bus", "SCL → BH1750")
wire((2, 9), (2, 15), "purple", "bus", "SCL → OLED")
wire((20, 12), (40, 21), "purple", "bus", "SCL → INA219")
wire((19, 15), (2, 5), "green", "bus", "SDA → BME280")
wire((2, 5), (2, 10), "green", "bus", "SDA → BH1750")
wire((2, 10), (2, 16), "green", "bus", "SDA → OLED")
wire((20, 15), (41, 21), "green", "bus", "SDA → INA219")
wire((20, 4), (2, 19), "blue", "signal", "GPIO4 → PIR OUT")
wire((19, 16), (7, 22), "blue", "signal", "GPIO10 → JP1-1")
wire((7, 23), (2, 22), "blue", "signal", "JP1-2 → relay IN")
wire((14, 16), (11, 25), "blue", "signal", "R5 → Q1 base")
wire((43, 6), (30, 4), "blue", "signal", "AO divider → GPIO1 (J3-4)")
wire((43, 9), (30, 5), "blue", "signal", "DO divider → GPIO2 (J3-5)")
wire((51, 4), (47, 8), "blue", "signal", "MQ-135 DO → R3")
wire((14, 6), (6, 2), "white", "led", "R7 → LIGHT R")
wire((14, 7), (6, 3), "white", "led", "R8 → LIGHT G")
wire((14, 5), (6, 4), "white", "led", "R9 → LIGHT B")
wire((14, 17), (6, 7), "white", "led", "R10 → AC R")
wire((14, 18), (6, 9), "white", "led", "R11 → AC G")
wire((14, 19), (6, 10), "white", "led", "R12 → AC B")
wire((14, 20), (6, 12), "white", "led", "R13 → STATUS R")
wire((14, 8), (6, 14), "white", "led", "R14 → STATUS G")
wire((14, 9), (6, 15), "white", "led", "R15 → STATUS B")

# ---------------------------------------------------------------- the schematic (rev F) as a netlist
EXPECTED = {
    "VBUS": {"X4.VCC", "F1.1"},
    "+5V": {"F1.2", "C1.+", "D3.A", "P1.VIN+", "P6.VCC", "P7.VCC", "P8.VCC"},
    "+5V_ESP": {"D3.K", "C3.1", "X1.21"},
    "+3V3": {"X1.1", "X1.2", "P3.VIN", "P4.VCC", "P5.VCC", "X3.VCC"},
    "SCL": {"X1.12", "P3.SCL", "P4.SCL", "P5.SCL", "X3.SCL"},
    "SDA": {"X1.15", "P3.SDA", "P4.SDA", "P5.SDA", "X3.SDA"},
    "PIR": {"X1.4", "P6.OUT"},
    "G10": {"X1.16", "R5.2", "JP1.1"},
    "QB": {"R5.1", "Q1.B", "R6.1"},
    "QC": {"Q1.C", "JP1.3"},
    "RELAY_IN": {"JP1.2", "P8.IN"},
    "G5": {"X1.5", "R9.2"}, "LB": {"R9.1", "P9.B"},
    "G6": {"X1.6", "R7.2"}, "LR": {"R7.1", "P9.R"},
    "G7": {"X1.7", "R8.2"}, "LG": {"R8.1", "P9.G"},
    "G11": {"X1.17", "R10.2"}, "AR": {"R10.1", "P10.R"},
    "G12": {"X1.18", "R11.2"}, "AG": {"R11.1", "P10.G"},
    "G13": {"X1.19", "R12.2"}, "AB": {"R12.1", "P10.B"},
    "G14": {"X1.20", "R13.2"}, "SR": {"R13.1", "P11.R"},
    "G15": {"X1.8", "R14.2"}, "SG": {"R14.1", "P11.G"},
    "G16": {"X1.9", "R15.2"}, "SB": {"R15.1", "P11.B"},
    "12V": {"P1.VOUT+", "C2.+", "X3.VIN+"},
    "SHUNT": {"X3.VIN−", "TB1.COM"},
    "FAN+": {"TB1.NO", "TB2.+", "D2.K"},
    "AO": {"P7.AO", "R1.1"}, "AO_DIV": {"R1.2", "R2.1", "X2.4"},
    "DO": {"P7.DO", "R3.1"}, "DO_DIV": {"R3.2", "R4.1", "X2.5"},
    "GND": {"X4.GND", "C1.−", "C2.−", "C3.2", "D2.A", "TB2.−", "Q1.E", "R6.2", "R2.2", "R4.2", "X1.22",
            "X2.1", "X2.21", "X2.22", "P3.GND", "P4.GND", "P4.ADDR", "P5.GND", "P6.GND", "P7.GND", "P8.GND",
            "P9.−", "P10.−", "P11.−", "X3.GND", "P1.VIN−", "P1.VOUT−"},
}


# ---------------------------------------------------------------- helpers
def pin_id(p, idx, name):
    return f"{p['ref']}.{idx + 1}" if p["ref"].startswith(("X1", "X2", "JP1")) else f"{p['ref']}.{name}"


def pins():
    """[(pin id, hole, net, part, pin name)]"""
    out = []
    for p in PARTS:
        for i, (name, h, net) in enumerate(p["pins"]):
            out.append((pin_id(p, i, name), h, net, p, name))
    return out


def seg_holes(a, b):
    (x1, y1), (x2, y2) = a, b
    assert x1 == x2 or y1 == y2, f"bare wire must be straight: {a} {b}"
    if x1 == x2:
        return [(x1, y) for y in range(min(y1, y2), max(y1, y2) + 1)]
    return [(x, y1) for x in range(min(x1, x2), max(x1, x2) + 1)]


def body(p):
    """Top-side footprint rectangle (x0, y0, x1, y1) in hole units, or None."""
    pts = [h for _, h, _ in p["pins"]]
    xs, ys = [h[0] for h in pts], [h[1] for h in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    horiz = max(xs) - min(xs) >= max(ys) - min(ys)
    k = p["kind"]
    if k in ("fheader", "mheader"):
        return (min(xs) - .5, min(ys) - .5, max(xs) + .5, max(ys) + .5)
    if k == "res":       # 1/4 W metal film: 6.3 x 2.4 mm
        a, b = 1.24, .47
    elif k == "diode":   # DO-41: 5.2 x 2.7 mm
        a, b = 1.03, .53
    elif k == "cap":     # ceramic disc 5 mm, 2.5 mm thick
        a, b = .99, .5
    elif k == "ptc":     # MF-R160: 7.4 x 3.1 mm
        a, b = 1.46, .62
    elif k == "ecap":    # 10 mm diameter
        r = 1.97
        return (cx - r, cy - r, cx + r, cy + r)
    elif k == "to92":
        return (min(xs) - .45, cy - .72, max(xs) + .45, cy + .72)
    elif k == "screw":   # KF301-2P: 10.0 x 7.2 mm
        a, b = 1.97, 1.42
    elif k == "pads":
        return None
    else:
        raise ValueError(k)
    return (cx - a, cy - b, cx + a, cy + b) if horiz else (cx - b, cy - a, cx + b, cy + a)


def overlap(r1, r2):
    return r1[0] < r2[2] and r2[0] < r1[2] and r1[1] < r2[3] and r2[1] < r1[3]


def wire_len_mm(w):
    (x1, y1), (x2, y2) = w["a"], w["b"]
    return int(round(((abs(x1 - x2) + abs(y1 - y2)) * 2.54 + 20) / 10.0) * 10)


class _UF:
    def __init__(self):
        self.p = {}

    def find(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def _connect():
    uf = _UF()
    by_id = {pid: h for pid, h, *_ in pins()}
    for s in BARE:
        hs = seg_holes(s["a"], s["b"])
        for h in hs:
            uf.union(hs[0], h)
    for w in WIRES:
        uf.union(w["a"], w["b"])
    for a, b in INTERNAL:
        uf.union(by_id[a], by_id[b])
    return uf, by_id


def check():
    problems = []
    pin_at = {}
    for pid, h, net, p, name in pins():
        x, y = h
        if not (1 <= x <= W and 1 <= y <= H):
            problems.append(f"{pid} off the board at {h}")
        if h in pin_at:
            problems.append(f"hole {hole(*h)} has two leads: {pin_at[h][0]} and {pid}")
        pin_at[h] = (pid, net)
    uf, by_id = _connect()

    on_bare = set()
    for s in BARE:
        for h in seg_holes(s["a"], s["b"]):
            on_bare.add(h)
            if not (1 <= h[0] <= W and 1 <= h[1] <= H):
                problems.append(f"bare wire off the board at {h}")
            if h in pin_at and pin_at[h][1] is None:
                problems.append(f"bare wire {hole(*s['a'])}–{hole(*s['b'])} touches unused pin {pin_at[h][0]}")
    ends = defaultdict(int)
    for w in WIRES:
        for h in (w["a"], w["b"]):
            ends[h] += 1
            if h not in pin_at and h not in on_bare:
                problems.append(f"wire '{w['note']}' ends in an empty hole {hole(*h)}")
    for h, n in ends.items():
        if n > 2:
            problems.append(f"{n} wire ends on pad {hole(*h)} (max 2)")

    groups = defaultdict(set)
    for h, (pid, net) in pin_at.items():
        groups[uf.find(h)].add((pid, net))
    for g in groups.values():
        nets = {n for _, n in g if n is not None}
        if len(nets) > 1:
            problems.append("SHORT: " + " + ".join(sorted(nets)) + "  (" + ", ".join(sorted(p for p, _ in g)) + ")")
        if len(g) > 1 and any(n is None for _, n in g):
            problems.append(f"unused pin connected: {sorted(g)}")
    for net, members in EXPECTED.items():
        missing = members - set(by_id)
        if missing:
            problems.append(f"{net}: not on the board: {sorted(missing)}")
        roots = {uf.find(by_id[m]) for m in members if m in by_id}
        if len(roots) > 1:
            problems.append(f"OPEN: {net} is in {len(roots)} pieces")
    declared = {m: n for n, ms in EXPECTED.items() for m in ms}
    for pid, h, net, p, name in pins():
        if net is not None and declared.get(pid) != net:
            problems.append(f"{pid}: layout says {net}, schematic says {declared.get(pid)}")

    bodies = [(p["ref"], body(p)) for p in PARTS if body(p)]
    for i in range(len(bodies)):
        for j in range(i + 1, len(bodies)):
            if overlap(bodies[i][1], bodies[j][1]):
                problems.append(f"bodies overlap: {bodies[i][0]} and {bodies[j][0]}")
        b = bodies[i][1]
        if b[0] < .5 or b[1] < .5 or b[2] > W + .5 or b[3] > H + .5:
            problems.append(f"{bodies[i][0]} hangs over the board edge {b}")
    own = {"U2": ("X1", "X2"), "U3m": ("X3",), "J1m": ("X4",)}
    for p in PARTS:
        if p["kind"] == "pads":
            for name, (x, y), _ in p["pins"]:
                r = (x - .3, y - .3, x + .3, y + .3)
                for ref, b in bodies:
                    if overlap(r, b):
                        problems.append(f"{p['ref']}.{name} wire hole {hole(x, y)} is under {ref}")
                for o in OVERLAYS:
                    if overlap(r, (o["x0"], o["y0"], o["x1"], o["y1"])):
                        problems.append(f"{p['ref']}.{name} wire hole is under the {o['label']}")
    for o in OVERLAYS:
        r = (o["x0"], o["y0"], o["x1"], o["y1"])
        for ref, b in bodies:
            if ref not in own[o["ref"]] and overlap(r, b):
                problems.append(f"{ref} is under the {o['label']}")
    return problems


def net_of_holes():
    """hole -> net name for every hole that carries copper."""
    uf, by_id = _connect()
    root_net = {uf.find(h): net for pid, h, net, *_ in pins() if net}
    holes = {h for _, h, *_ in pins()} | {h for s in BARE for h in seg_holes(s["a"], s["b"])}
    holes |= {h for w in WIRES for h in (w["a"], w["b"])}
    return {h: root_net.get(uf.find(h)) for h in holes}


if __name__ == "__main__":
    probs = check()
    print(f"{len(PARTS)} parts, {len(pins())} leads, {len(BARE)} bare links, {len(WIRES)} insulated wires, "
          f"{sum(wire_len_mm(w) for w in WIRES) / 1000:.1f} m of insulated wire, {len(EXPECTED)} nets")
    print("\n".join(probs) if probs else
          "CHECK PASSED: every schematic net connected, no shorts, no hole used twice, no bodies overlapping")
