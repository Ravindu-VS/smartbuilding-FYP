"""The KiCad schematic (docs/wiring/kicad) against its own rules, the perfboard layout and the firmware.

The netlist is the one kicad-cli exported (committed as docs/wiring/kicad/room101/room101.xml), so these run
without KiCad. docs/wiring/kicad/check_schematic.py re-exports it when kicad-cli is installed."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "docs", "wiring", "kicad"))
import check_schematic as C  # noqa: E402
import room101_sch as G  # noqa: E402


@pytest.fixture(scope="module")
def netlist():
    return C.load_netlist()


def test_every_part_is_in_the_netlist(netlist):
    comps, _ = netlist
    assert {p["ref"] for p in G.PARTS} == set(comps)


@pytest.mark.parametrize("check", ["erc", "generator", "harness", "layout", "firmware"])
def test_schematic_check(netlist, check):
    comps, nets = netlist
    fn = {"erc": lambda: C.erc(nets), "generator": lambda: C.against_generator(comps, nets),
          "harness": lambda: C.against_harness(nets), "layout": lambda: C.against_layout(nets),
          "firmware": lambda: C.against_firmware(nets)}[check]
    assert fn() == []


def test_checks_catch_mistakes(netlist):
    comps, nets = netlist
    swapped = {k: list(v) for k, v in nets.items()}
    # a BH1750 cable with SCL and SDA swapped
    swapped["I2C_SCL"] = [(r, "4" if (r, p) == ("U5", "3") else p, t) for r, p, t in swapped["I2C_SCL"]]
    assert C.against_harness(swapped)
    # the +5V rail without its power flag
    saved = G.PWR_FLAGS
    try:
        G.PWR_FLAGS = []
        assert any("+5V" in p for p in C.erc(nets))
    finally:
        G.PWR_FLAGS = saved
    # a divider resistor missing from the board net
    broken = dict(nets, MQ_AO=[n for n in nets["MQ_AO"] if n[0] != "R1"])
    assert C.against_layout(broken)


def test_bom_covers_every_part():
    refs = [r.strip() for row in G.bom_rows() for r in row["refs"].split(",")]
    assert sorted(refs) == sorted(p["ref"] for p in G.PARTS)
    assert all(row["description"] for row in G.bom_rows())
