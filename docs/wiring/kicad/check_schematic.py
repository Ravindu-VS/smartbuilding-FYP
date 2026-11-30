"""Check the Room 101 schematic.

1. Electrical rules on KiCad's own netlist (KiCad 7's command line has no ERC, so the rules that matter
   are applied here): unconnected pins, undriven power inputs, power-output and output conflicts,
   inputs with no possible driver, no-connect pins that are connected.
2. Every net in KiCad's netlist is exactly the net the generator meant (catches a label landing on the
   wrong pin), and every cable or socket joins pin i of the board connector to pin i of its module.
3. The carrier-board part of the schematic equals the perfboard layout's netlist.
4. The ESP32 pins equal the firmware's PIN_ defines.

    python docs/wiring/kicad/check_schematic.py          # re-exports the netlist when kicad-cli is installed
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import room101_sch as G  # noqa: E402

NETFILE = os.path.join(HERE, "room101", "room101.xml")
SKETCH = os.path.join(ROOT, "esp32", "esp32_smart_building", "esp32_smart_building.ino")


def export_netlist():
    if shutil.which("kicad-cli") is None:
        return False
    G.write()
    # kicadxml keeps the off-board modules; the S-expression netlist drops parts excluded from the board
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml", "-o", NETFILE,
                    os.path.join(HERE, "room101", "room101.kicad_sch")], check=True, capture_output=True)
    return True


def load_netlist(path=NETFILE):
    import xml.etree.ElementTree as ET
    root = ET.parse(path).getroot()
    comps = {c.get("ref"): dict(value=c.findtext("value")) for c in root.iter("comp")}
    nets = {}
    for n in root.find("nets").iter("net"):
        nets[n.get("name").lstrip("/")] = [(nd.get("ref"), nd.get("pin"), nd.get("pintype") or "")
                                           for nd in n.iter("node")]
    return comps, nets


def erc(nets):
    problems = []
    nc = {(p["ref"], pin) for p in G.PARTS for pin, n in p["nets"].items() if n == "NC"}
    flagged = {G.PARTS[[q["ref"] for q in G.PARTS].index(r)]["nets"][pin] for r, pin in G.PWR_FLAGS}
    for name, nodes in nets.items():
        types = [t.split("+")[0] for _, _, t in nodes]
        refs = {(r, p) for r, p, _ in nodes}
        if len(nodes) == 1 and next(iter(refs)) not in nc:
            problems.append(f"unconnected pin {nodes[0][0]}.{nodes[0][1]} ({name})")
        if len(nodes) > 1 and refs & nc:
            problems.append(f"no-connect pin is connected: {sorted(refs & nc)} on {name}")
        if "power_in" in types and "power_out" not in types and name not in flagged:
            problems.append(f"power input not driven on {name}: {[f'{r}.{p}' for r, p, t in nodes if t.startswith('power_in')]}")
        if types.count("power_out") > 1:
            problems.append(f"two power outputs on {name}")
        if types.count("output") + types.count("power_out") > 1:
            problems.append(f"output conflict on {name}")
        if types and all(t == "input" for t in types):
            problems.append(f"inputs with no driver on {name}")
    return problems


def against_generator(comps, nets):
    problems = []
    want = {n: {tuple(m.split(".", 1)) for m in members} for n, members in G.NETS.items()}
    got = {n: {(r, p) for r, p, _ in nodes} for n, nodes in nets.items()}
    for n, members in want.items():
        if got.get(n) != members:
            problems.append(f"net {n}: generator {sorted(members)} vs KiCad {sorted(got.get(n, []))}")
    for p in G.PARTS:
        if p["ref"] not in comps and p["nets"]:
            problems.append(f"{p['ref']} missing from the netlist")
    return problems


def _layout():
    spec = importlib.util.spec_from_file_location("perfboard_layout",
                                                  os.path.join(ROOT, "docs", "wiring", "perfboard", "layout.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PIN_BY_NAME = {"ecap": {"+": "1", "−": "2"}, "diode": {"K": "1", "A": "2"}, "to92": {"C": "1", "B": "2", "E": "3"}}


def layout_pin_number(p, idx, name):
    if p["kind"] in PIN_BY_NAME:
        return PIN_BY_NAME[p["kind"]][name]
    return str(idx + 1)


def against_layout(nets):
    """The perfboard connects exactly what the schematic connects, for every part on the board."""
    L = _layout()
    problems = []
    board_refs = {p["ref"] for p in L.PARTS}
    sch_board = {p["ref"] for p in G.PARTS if p["board"] and p["nets"]}
    if board_refs != sch_board:
        problems.append(f"board parts differ: layout only {sorted(board_refs - sch_board)}, "
                        f"schematic only {sorted(sch_board - board_refs)}")
    to_num = {}
    for p in L.PARTS:
        for i, (name, h, net) in enumerate(p["pins"]):
            to_num[L.pin_id(p, i, name)] = (p["ref"], layout_pin_number(p, i, name))
    layout_sets = sorted(sorted(to_num[m] for m in members) for members in L.EXPECTED.values())
    sch_sets = []
    for name, nodes in nets.items():
        s = sorted({(r, p) for r, p, _ in nodes if r in board_refs})
        if len(s) > 1:
            sch_sets.append(s)
    sch_sets.sort()
    # schematic nets that only join a socket pin to its module (unused ESP32 pins) leave one board pin
    if layout_sets != sch_sets:
        a, b = {tuple(x) for x in layout_sets}, {tuple(x) for x in sch_sets}
        for x in sorted(a - b):
            problems.append(f"layout net not in schematic: {x}")
        for x in sorted(b - a):
            problems.append(f"schematic net not on the board: {x}")
    return problems


def against_firmware(nets):
    pins = {m.group(1): int(m.group(2)) for m in re.finditer(r"#define (PIN_\w+) (\d+)", open(SKETCH).read())}
    gpio_net = {}
    for name, nodes in nets.items():
        for r, p, _ in nodes:
            if r == "U2":
                gpio_net[p] = name
    pin_of_gpio = {}
    for hdr, lst in (("J1", G.J1_PINS), ("J3", G.J3_PINS)):
        for i, (n, _) in enumerate(lst):
            m = re.search(r"GPIO(\d+)", n)
            if m:
                pin_of_gpio[int(m.group(1))] = f"{hdr}-{i + 1}"
    expect = {"PIN_SDA": "I2C_SDA", "PIN_SCL": "I2C_SCL", "PIN_PIR": "PIR_OUT", "PIN_RELAY": "RELAY_CTRL",
              "PIN_MQ135_AO": "MQ_AO_DIV", "PIN_MQ135_DO": "MQ_DO_DIV", "PIN_RGB_R": "LIGHT_R", "PIN_RGB_G": "LIGHT_G",
              "PIN_RGB_B": "LIGHT_B", "PIN_AC_R": "AC_R", "PIN_AC_G": "AC_G", "PIN_AC_B": "AC_B",
              "PIN_ST_R": "STATUS_R", "PIN_ST_G": "STATUS_G", "PIN_ST_B": "STATUS_B"}
    problems = []
    for define, net in expect.items():
        if define not in pins:
            problems.append(f"{define} not in the firmware")
            continue
        got = gpio_net.get(pin_of_gpio.get(pins[define], "?"))
        if got != net:
            problems.append(f"{define} = GPIO{pins[define]}: schematic net {got}, expected {net}")
    return problems


def against_harness(nets):
    """Board connector pin i and module pin i are one conductor: they must be on the same net."""
    where = {(r, p): name for name, nodes in nets.items() for r, p, _ in nodes}
    problems = []
    for a, b in G.HARNESS:
        if where.get(a) != where.get(b):
            problems.append(f"{a[0]}.{a[1]} is on {where.get(a)} but {b[0]}.{b[1]} is on {where.get(b)}")
    return problems


def run(export=True):
    exported = export_netlist() if export else False
    comps, nets = load_netlist()
    report = {"erc": erc(nets), "generator": against_generator(comps, nets), "harness": against_harness(nets),
              "layout": against_layout(nets), "firmware": against_firmware(nets)}
    return exported, comps, nets, report


if __name__ == "__main__":
    exported, comps, nets, report = run()
    pins = sum(len(v) for v in nets.values())
    print(f"netlist {'re-exported by kicad-cli' if exported else 'from the committed file'}: "
          f"{len(comps)} components, {len(nets)} nets, {pins} pins")
    bad = 0
    for k, v in report.items():
        print(f"{k:10s} {'OK' if not v else f'{len(v)} problem(s)'}")
        for x in v:
            print("   ", x)
        bad += len(v)
    sys.exit(1 if bad else 0)
