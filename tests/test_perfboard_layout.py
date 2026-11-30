"""The Room 101 perfboard layout (docs/wiring/perfboard/layout.py) must match the rev F netlist and the firmware pins."""
import importlib.util
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKETCH = os.path.join(ROOT, "esp32", "esp32_smart_building", "esp32_smart_building.ino")


def _layout():
    spec = importlib.util.spec_from_file_location("perfboard_layout",
                                                  os.path.join(ROOT, "docs", "wiring", "perfboard", "layout.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_layout_connects_exactly_the_netlist():
    assert _layout().check() == []


def test_checker_catches_a_short_and_an_open():
    L = _layout()
    L.BARE.append(dict(a=(12, 29), b=(12, 31), group="x", note=""))  # GND drop pushed onto the +5 V rail
    assert any(p.startswith("SHORT") and "+5V" in p and "GND" in p for p in L.check())
    L = _layout()
    L.BARE[:] = [b for b in L.BARE if b["note"] != "SDA stub"]
    assert L.check()


def _gpio_net(L, gpio):
    for header in (L.J1, L.J3):
        for name, net in header:
            if name == str(gpio):
                return net
    raise AssertionError(f"GPIO{gpio} is not on a header")


def test_header_pins_match_the_firmware():
    L = _layout()
    pins = {m.group(1): int(m.group(2)) for m in re.finditer(r"#define (PIN_\w+) (\d+)", open(SKETCH).read())}
    direct = {"PIN_SDA": "SDA", "PIN_SCL": "SCL", "PIN_PIR": "PIR", "PIN_RELAY": "G10",
              "PIN_MQ135_AO": "AO_DIV", "PIN_MQ135_DO": "DO_DIV"}
    for define, net in direct.items():
        assert _gpio_net(L, pins[define]) == net, define
    # each LED channel: GPIO -> series resistor -> the right pin of the right LED connector
    led = {"PIN_RGB_R": "P9.R", "PIN_RGB_G": "P9.G", "PIN_RGB_B": "P9.B", "PIN_AC_R": "P10.R", "PIN_AC_G": "P10.G",
           "PIN_AC_B": "P10.B", "PIN_ST_R": "P11.R", "PIN_ST_G": "P11.G", "PIN_ST_B": "P11.B"}
    nets = {pid: net for pid, _, net, _, _ in L.pins()}
    for define, connector_pin in led.items():
        gnet = _gpio_net(L, pins[define])
        res = [p for p in L.PARTS if p["kind"] == "res" and p["pins"][1][2] == gnet]
        assert len(res) == 1, define
        assert res[0]["pins"][0][2] == nets[connector_pin], define
        expected = "150 Ω" if define.endswith("_R") else "68 Ω"
        assert res[0]["value"] == expected, define
