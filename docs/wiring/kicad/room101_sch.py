"""Room 101 node, hardware rev F: the complete schematic as data, written out as a KiCad 7 project.

    python docs/wiring/kicad/room101_sch.py          # writes docs/wiring/kicad/room101/*.kicad_sch, .kicad_pro, sym lib

Every part of the system is here: the power bank and both of its ports, the USB entry, the fuse and bulk
capacitor, the ESP32 5 V feed, the 12 V boost, the ESP32-S3-DevKitC-1 and its sockets, all sensors with their
headers, the INA219 in the fan supply, the relay driver and jumper, the relay module, the fan and its flyback
diode, the three RGB LEDs with their resistors, the Raspberry Pi 4B with its cable, and the mounting holes.

Connectivity is by net labels: each pin ends in a short wire with a label (local, or global when the net is
used on several sheets) or a power symbol. NETS below is the single source; tests compare it with the
perfboard layout (docs/wiring/perfboard/layout.py) and the firmware pins.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kisch import (S, dump, effects, lib_symbol, module_symbol, outward, power_symbol_clone,  # noqa: E402
                   uid, xform)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "room101")
PROJECT = "room101"
DATE = "2026-11-29"
REV = "F"
ROOT = uid("root-sheet")

SHEETS = [  # file, title, page
    ("power", "Power: bank, USB entry, 5 V rail, ESP32 feed, 12 V boost", 2),
    ("mcu", "MCU: ESP32-S3-DevKitC-1 on two 1x22 sockets", 3),
    ("sensors", "Sensors: I2C bus, INA219 fan-supply monitor, PIR, MQ-135 with dividers", 4),
    ("actuators", "Actuators and indicators: relay driver, CW-020, fan, RGB LEDs", 5),
    ("edge", "Edge node: Raspberry Pi 4B and its supply", 6),
]

# ------------------------------------------------------------------ custom symbols
J1_PINS = [("3V3", "power_out"), ("3V3", "passive"),   # one driver per net: the second 3V3 pin is the same rail
           ("RST", "input"), ("GPIO4", "bidirectional"),
           ("GPIO5", "bidirectional"), ("GPIO6", "bidirectional"), ("GPIO7", "bidirectional"),
           ("GPIO15", "bidirectional"), ("GPIO16", "bidirectional"), ("GPIO17", "bidirectional"),
           ("GPIO18", "bidirectional"), ("GPIO8", "bidirectional"), ("GPIO3", "bidirectional"),
           ("GPIO46", "bidirectional"), ("GPIO9", "bidirectional"), ("GPIO10", "bidirectional"),
           ("GPIO11", "bidirectional"), ("GPIO12", "bidirectional"), ("GPIO13", "bidirectional"),
           ("GPIO14", "bidirectional"), ("5V", "power_in"), ("GND", "power_in")]
J3_PINS = [("GND", "power_in"), ("U0TXD/GPIO43", "output"), ("U0RXD/GPIO44", "input"), ("GPIO1", "bidirectional"),
           ("GPIO2", "bidirectional"), ("GPIO42", "bidirectional"), ("GPIO41", "bidirectional"),
           ("GPIO40", "bidirectional"), ("GPIO39", "bidirectional"), ("GPIO38", "bidirectional"),
           ("GPIO37", "bidirectional"), ("GPIO36", "bidirectional"), ("GPIO35", "bidirectional"),
           ("GPIO0/BOOT", "bidirectional"), ("GPIO45", "bidirectional"), ("GPIO48/RGB", "bidirectional"),
           ("GPIO47", "bidirectional"), ("GPIO21", "bidirectional"), ("GPIO20/USB_D+", "bidirectional"),
           ("GPIO19/USB_D-", "bidirectional"), ("GND", "power_in"), ("GND", "power_in")]


def mk(name, ref, left=(), right=(), width=20.32, title=None, extra=(), pin_len=2.54):
    return module_symbol(name, ref, left, right, width=width, title=title, extra_text=extra, pin_len=pin_len)


def P(*names_types):
    return [(str(i + 1), n, t) for i, (n, t) in enumerate(names_types)]


CUSTOM = {
    "room101:ESP32-S3-DevKitC-1": mk(
        "ESP32-S3-DevKitC-1", "U",
        [(f"J1-{i + 1}", n, t) for i, (n, t) in enumerate(J1_PINS)],
        [(f"J3-{i + 1}", n, t) for i, (n, t) in enumerate(J3_PINS)], width=55.88, pin_len=7.62,
        extra=["ESP32-S3-WROOM-1 module (N8R8)", "on board: 3V3 LDO, USB-UART, USB-OTG,",
               "RGB LED on GPIO48, BOOT and RST buttons"]),
    "room101:PowerBank_2xUSB-A": mk(
        "PowerBank_2xUSB-A", "PB", [],
        [("1", "USB1 VBUS", "power_out"), ("2", "USB1 D-", "passive"), ("3", "USB1 D+", "passive"),
         ("4", "USB1 GND", "power_out"), ("5", "USB2 VBUS", "power_out"), ("6", "USB2 D-", "passive"),
         ("7", "USB2 D+", "passive"), ("8", "USB2 GND", "power_out")], width=30.48,
        extra=["20000 mAh", "74 Wh, 22.5 W"]),
    "room101:USB-A_Plug_Breakout": mk("USB-A_Plug_Breakout", "J", P(
        ("VBUS", "passive"), ("D-", "passive"), ("D+", "passive"), ("GND", "passive")), width=17.78),
    "room101:MT3608_Module": mk("MT3608_Module", "U", [("1", "VIN+", "power_in"), ("2", "VIN-", "power_in")],
                                [("3", "VOUT+", "power_out"), ("4", "VOUT-", "passive")], width=25.4,
                                extra=["2 A boost, set 12.0 V"]),
    "room101:INA219_Module": mk("INA219_Module", "U",
                                [("1", "VCC", "power_in"), ("2", "GND", "power_in"), ("3", "SCL", "input"),
                                 ("4", "SDA", "bidirectional")],
                                [("6", "VIN+", "passive"), ("5", "VIN-", "passive")], width=25.4,
                                extra=["R100 shunt, addr 0x40"]),
    "room101:BME280_Module": mk("BME280_Module", "U", P(
        ("VIN", "power_in"), ("GND", "power_in"), ("SCL", "input"), ("SDA", "bidirectional")), width=17.78),
    "room101:BH1750_Module": mk("BH1750_Module", "U", P(
        ("VCC", "power_in"), ("GND", "power_in"), ("SCL", "input"), ("SDA", "bidirectional"), ("ADDR", "input")),
        width=17.78),
    "room101:OLED_SSD1306_I2C": mk("OLED_SSD1306_I2C", "U", P(
        ("GND", "power_in"), ("VCC", "power_in"), ("SCL", "input"), ("SDA", "bidirectional")), width=17.78),
    "room101:MQ-135_Module": mk("MQ-135_Module", "U", P(
        ("VCC", "power_in"), ("GND", "power_in"), ("DO", "output"), ("AO", "output")), width=22.86,
        extra=["heater 5 V, about 150 mA"]),
    "room101:HC-SR501": mk("HC-SR501", "U", P(("VCC", "power_in"), ("OUT", "output"), ("GND", "power_in")),
                           width=17.78, extra=["OUT 3.3 V high"]),
    "room101:CW-020_Relay_Module": mk(
        "CW-020_Relay_Module", "K", [("1", "IN", "input"), ("2", "VCC", "power_in"), ("3", "GND", "power_in")],
        [("4", "COM", "passive"), ("5", "NO", "passive"), ("6", "NC", "passive")], width=27.94,
        extra=["5 V coil, 10 A contacts"]),
    "room101:HW-478_RGB_Module": mk("HW-478_RGB_Module", "LED", P(
        ("R", "passive"), ("G", "passive"), ("B", "passive"), ("-", "passive")), width=17.78,
        extra=["common cathode"]),
    "room101:RaspberryPi_4B": mk(
        "RaspberryPi_4B", "A", [("1", "USB-C VBUS", "power_in"), ("2", "USB-C GND", "power_in")], [], width=50.8,
        extra=["BCM2711, Wi-Fi 802.11ac, BLE 5.0", "Mosquitto :1883, edge brain :8001", "40-pin GPIO header: not used"]),
    "room101:Cable_USB-A_USB-C": mk("Cable_USB-A_USB-C", "W", [("1", "A VBUS", "passive"), ("2", "A GND", "passive")],
                                    [("3", "C VBUS", "passive"), ("4", "C GND", "passive")], width=20.32,
                                    extra=["3 A rated, <= 1 m"]),
}
CUSTOM["room101:+5V_ESP"] = power_symbol_clone("+5V", "+5V_ESP")
POWER_NETS = {"GND": "power:GND", "+5V": "power:+5V", "+3V3": "power:+3V3", "+12V": "power:+12V",
              "VBUS": "power:VBUS", "+5V_ESP": "room101:+5V_ESP"}
DOWN_POWER = {"GND"}


def symbol(lib_id):
    if lib_id in CUSTOM:
        return CUSTOM[lib_id]
    lib, name = lib_id.split(":")
    return lib_symbol(lib, name)


# ------------------------------------------------------------------ parts
PARTS = []
FP = {
    "R": "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    "CP": "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm",
    "C": "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm",
    "D": "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal",
    "TO92": "Package_TO_SOT_THT:TO-92_Inline",
    "TB": "TerminalBlock:TerminalBlock_bornier-2_P5.08mm",
    "MH": "MountingHole:MountingHole_3.2mm_M3",
}


def hdr(n, kind="PinHeader"):
    pref = "PinHeader" if kind == "PinHeader" else "PinSocket"
    return f"Connector_{pref}_2.54mm:{pref}_1x{n:02d}_P2.54mm_Vertical"


def part(ref, lib_id, value, sheet, at, nets, rot=0, mirror=False, fp="", mpn="", mfr="", desc="", board=True,
         stub=2.54, tpos=None):
    PARTS.append(dict(ref=ref, lib_id=lib_id, value=value, sheet=sheet, at=at, rot=rot, mirror=mirror, nets=nets,
                      fp=fp, mpn=mpn, mfr=mfr, desc=desc, board=board, stub=stub, tpos=tpos))


g = 2.54  # grid

# ---- sheet 2: power
part("PB1", "room101:PowerBank_2xUSB-A", "Baseus PPADM205", "power", (20 * g, 26 * g),
     {"1": "VBUS", "2": "USB1_DM", "3": "USB1_DP", "4": "GND", "5": "PI_VBUS", "6": "NC", "7": "NC", "8": "PI_GND"},
     mpn="PPADM205", mfr="Baseus", desc="Power bank 20000 mAh 74 Wh 22.5 W, 2x USB-A out", board=False, stub=5.08)
part("J1", "room101:USB-A_Plug_Breakout", "USB-A plug breakout", "power", (55 * g, 24 * g),
     {"1": "VBUS", "2": "USB1_DM", "3": "USB1_DP", "4": "GND"}, desc="USB-A male to 4-pin 2.54 mm adapter board",
     board=False, stub=5.08)
part("X4", "Connector_Generic:Conn_01x04", "USB IN socket", "power", (75 * g, 24 * g),
     {"1": "VBUS", "2": "USB1_DM", "3": "USB1_DP", "4": "GND"}, fp=hdr(4, "PinSocket"), desc="Female socket 1x4 2.54 mm",
     stub=5.08)
part("F1", "Device:Polyfuse", "1.6 A hold", "power", (92 * g, 20 * g), {"1": "VBUS", "2": "+5V"}, rot=90,
     mpn="MF-R160", mfr="Bourns", desc="PTC resettable fuse 1.6 A hold 3.2 A trip 30 V radial", stub=5.08)
part("C1", "Device:C_Polarized", "470uF 25V", "power", (104 * g, 24 * g), {"1": "+5V", "2": "GND"}, fp=FP["CP"],
     mpn="EEU-FR1E471", mfr="Panasonic", desc="Aluminium electrolytic 470 uF 25 V 10x12.5 mm low ESR")
part("D3", "Device:D_Schottky", "1N5819", "power", (92 * g, 38 * g), {"1": "+5V_ESP", "2": "+5V"}, rot=180,
     fp=FP["D"], mpn="1N5819", mfr="onsemi / Vishay", desc="Schottky 1 A 40 V DO-41, ESP32 5 V feed", stub=5.08)
part("C3", "Device:C", "100nF", "power", (104 * g, 41 * g), {"1": "+5V_ESP", "2": "GND"}, fp=FP["C"],
     mpn="C320C104K5R5TA", mfr="KEMET", desc="Ceramic 100 nF 50 V X7R 5.08 mm")
part("P1", "Connector_Generic:Conn_01x04", "MT3608 wire pads", "power", (26 * g, 64 * g),
     {"1": "+5V", "2": "GND", "3": "GND", "4": "+12V"}, desc="4 wire holes: VIN+ AE33, VIN- AC33, VOUT- AC32, VOUT+ U34",
     stub=5.08)
part("U1", "room101:MT3608_Module", "MT3608 boost 5 V to 12 V", "power", (55 * g, 64 * g),
     {"1": "+5V", "2": "GND", "3": "+12V", "4": "GND"}, desc="MT3608 DC-DC step-up module, set to 12.0 V", board=False,
     stub=5.08)
part("C2", "Device:C_Polarized", "470uF 25V", "power", (80 * g, 64 * g), {"1": "+12V", "2": "GND"}, fp=FP["CP"],
     mpn="EEU-FR1E471", mfr="Panasonic", desc="Aluminium electrolytic 470 uF 25 V 10x12.5 mm low ESR")
for i, (x, y) in enumerate([(122, 64), (130, 64), (138, 64), (146, 64)], 1):
    part(f"H{i}", "Mechanical:MountingHole", "M3", "power", (x * g, y * g), {}, fp=FP["MH"],
         desc="Board corner hole, 3.2 mm, M3 nylon standoff")

# ---- sheet 3: MCU
esp_nets = {}
J1_NETS = [("+3V3"), ("+3V3"), ("U2_RST"), ("PIR_OUT"), ("LIGHT_B"), ("LIGHT_R"), ("LIGHT_G"), ("STATUS_G"),
           ("STATUS_B"), ("U2_GPIO17"), ("U2_GPIO18"), ("I2C_SCL"), ("U2_GPIO3"), ("U2_GPIO46"), ("I2C_SDA"),
           ("RELAY_CTRL"), ("AC_R"), ("AC_G"), ("AC_B"), ("STATUS_R"), ("+5V_ESP"), ("GND")]
J3_NETS = ["GND", "U2_TXD0", "U2_RXD0", "MQ_AO_DIV", "MQ_DO_DIV"] + \
    [f"U2_J3_{i:02d}" for i in range(6, 21)] + ["GND", "GND"]
for i, n in enumerate(J1_NETS):
    esp_nets[f"J1-{i + 1}"] = n
for i, n in enumerate(J3_NETS):
    esp_nets[f"J3-{i + 1}"] = n
part("U2", "room101:ESP32-S3-DevKitC-1", "ESP32-S3-DevKitC-1 v1.0", "mcu", (80 * g, 55 * g), esp_nets,
     mpn="ESP32-S3-DevKitC-1-N8R8", mfr="Espressif", desc="ESP32-S3 dev board, plugs into X1/X2", board=False,
     stub=5.08)
part("X1", "Connector_Generic:Conn_01x22", "ESP32 J1 socket", "mcu", (22 * g, 55 * g),
     {str(i + 1): n for i, n in enumerate(J1_NETS)}, fp=hdr(22, "PinSocket"),
     desc="Female socket 1x22 2.54 mm, column 20", stub=5.08)
part("X2", "Connector_Generic:Conn_01x22", "ESP32 J3 socket", "mcu", (142 * g, 55 * g),
     {str(i + 1): n for i, n in enumerate(J3_NETS)}, fp=hdr(22, "PinSocket"),
     desc="Female socket 1x22 2.54 mm, column 30, 25.4 mm from X1", stub=5.08)

# ---- sheet 4: sensors
part("P3", "Connector_Generic:Conn_01x04", "BME280", "sensors", (12 * g, 18 * g),
     {"1": "+3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"}, fp=hdr(4), desc="Pin header 1x4 2.54 mm", stub=5.08)
part("U4", "room101:BME280_Module", "GY-BME280 (0x76)", "sensors", (32 * g, 18 * g),
     {"1": "+3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA"}, desc="Temperature, humidity, pressure, I2C 0x76",
     board=False, stub=5.08)
part("P4", "Connector_Generic:Conn_01x05", "BH1750", "sensors", (60 * g, 18 * g),
     {"1": "+3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA", "5": "GND"}, fp=hdr(5), desc="Pin header 1x5 2.54 mm",
     stub=5.08)
part("U5", "room101:BH1750_Module", "GY-302 BH1750 (0x23)", "sensors", (80 * g, 18 * g),
     {"1": "+3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA", "5": "GND"}, desc="Ambient light, I2C 0x23 (ADDR low)",
     board=False, stub=5.08)
part("P5", "Connector_Generic:Conn_01x04", "OLED", "sensors", (108 * g, 18 * g),
     {"1": "GND", "2": "+3V3", "3": "I2C_SCL", "4": "I2C_SDA"}, fp=hdr(4), desc="Pin header 1x4 2.54 mm", stub=5.08)
part("U6", "room101:OLED_SSD1306_I2C", "JMD0.96A-2 0.96in OLED (0x3C)", "sensors", (128 * g, 18 * g),
     {"1": "GND", "2": "+3V3", "3": "I2C_SCL", "4": "I2C_SDA"}, desc="128x64 SSD1306 OLED, I2C 0x3C", board=False,
     stub=5.08)
part("X3", "Connector_Generic:Conn_01x06", "INA219 socket", "sensors", (12 * g, 46 * g),
     {"1": "+3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA", "5": "FAN_SUPPLY", "6": "+12V"}, fp=hdr(6, "PinSocket"),
     desc="Female socket 1x6 2.54 mm", stub=5.08)
part("U3", "room101:INA219_Module", "CJMCU-219 INA219 (0x40)", "sensors", (32 * g, 46 * g),
     {"1": "+3V3", "2": "GND", "3": "I2C_SCL", "4": "I2C_SDA", "5": "FAN_SUPPLY", "6": "+12V"},
     desc="High-side current/voltage monitor in the 12 V fan supply, I2C 0x40", board=False, stub=5.08)
part("P6", "Connector_Generic:Conn_01x03", "PIR", "sensors", (60 * g, 46 * g),
     {"1": "+5V", "2": "PIR_OUT", "3": "GND"}, fp=hdr(3), desc="Pin header 1x3 2.54 mm", stub=5.08)
part("U8", "room101:HC-SR501", "HC-SR501 PIR", "sensors", (80 * g, 46 * g),
     {"1": "+5V", "2": "PIR_OUT", "3": "GND"}, desc="PIR motion sensor, 5 V supply, 3.3 V output", board=False,
     stub=5.08)
part("P7", "Connector_Generic:Conn_01x04", "MQ-135", "sensors", (12 * g, 72 * g),
     {"1": "+5V", "2": "GND", "3": "MQ_DO", "4": "MQ_AO"}, fp=hdr(4), desc="Pin header 1x4 2.54 mm", stub=5.08)
part("U7", "room101:MQ-135_Module", "MQ-135 module", "sensors", (32 * g, 72 * g),
     {"1": "+5V", "2": "GND", "3": "MQ_DO", "4": "MQ_AO"}, desc="Gas sensor module, 5 V heater; outputs up to 5 V",
     board=False, stub=5.08)
part("R1", "Device:R", "10k", "sensors", (62 * g, 68 * g), {"1": "MQ_AO", "2": "MQ_AO_DIV"}, rot=90, fp=FP["R"],
     mpn="MFR-25FBF52-10K", mfr="Yageo", desc="Metal film 10 k 1 % 1/4 W", stub=5.08)
part("R2", "Device:R", "15k", "sensors", (72 * g, 72 * g), {"1": "MQ_AO_DIV", "2": "GND"}, fp=FP["R"],
     mpn="MFR-25FBF52-15K", mfr="Yageo", desc="Metal film 15 k 1 % 1/4 W", stub=5.08)
part("R3", "Device:R", "10k", "sensors", (90 * g, 68 * g), {"1": "MQ_DO", "2": "MQ_DO_DIV"}, rot=90, fp=FP["R"],
     mpn="MFR-25FBF52-10K", mfr="Yageo", desc="Metal film 10 k 1 % 1/4 W", stub=5.08)
part("R4", "Device:R", "22k", "sensors", (100 * g, 72 * g), {"1": "MQ_DO_DIV", "2": "GND"}, fp=FP["R"],
     mpn="MFR-25FBF52-22K", mfr="Yageo", desc="Metal film 22 k 1 % 1/4 W", stub=5.08)

# ---- sheet 5: actuators and indicators
part("R5", "Device:R", "1k", "actuators", (18 * g, 20 * g), {"1": "Q1_B", "2": "RELAY_CTRL"}, rot=270, fp=FP["R"],
     mpn="MFR-25FBF52-1K", mfr="Yageo", desc="Metal film 1 k 1 % 1/4 W", stub=5.08)
part("R6", "Device:R", "10k", "actuators", (28 * g, 26 * g), {"1": "Q1_B", "2": "GND"}, fp=FP["R"],
     mpn="MFR-25FBF52-10K", mfr="Yageo", desc="Metal film 10 k 1 % 1/4 W", stub=5.08)
part("Q1", "Transistor_BJT:BC547", "BC547B", "actuators", (36 * g, 20 * g), {"1": "Q1_C", "2": "Q1_B", "3": "GND"},
     fp=FP["TO92"], mpn="BC547BG", mfr="onsemi", desc="NPN 45 V 100 mA TO-92 (C-B-E), relay option A", stub=5.08)
part("JP1", "Jumper:Jumper_3_Open", "Relay option", "actuators", (54 * g, 20 * g),
     {"1": "RELAY_CTRL", "2": "RELAY_IN", "3": "Q1_C"}, fp=hdr(3),
     desc="Pin header 1x3 + jumper cap: 1-2 option B (direct), 2-3 option A (via Q1)", stub=5.08)
part("P8", "Connector_Generic:Conn_01x03", "RELAY", "actuators", (74 * g, 20 * g),
     {"1": "RELAY_IN", "2": "+5V", "3": "GND"}, fp=hdr(3), desc="Pin header 1x3 2.54 mm", stub=5.08)
part("K1", "room101:CW-020_Relay_Module", "CW-020 relay module", "actuators", (96 * g, 20 * g),
     {"1": "RELAY_IN", "2": "+5V", "3": "GND", "4": "FAN_SUPPLY", "5": "FAN_POS", "6": "NC"},
     desc="1-channel 5 V relay module; fan on COM-NO", board=False, stub=5.08)
part("TB1", "Connector:Screw_Terminal_01x02", "RELAY COM/NO", "actuators", (122 * g, 20 * g),
     {"1": "FAN_SUPPLY", "2": "FAN_POS"}, fp=FP["TB"], mpn="KF301-2P", desc="Screw terminal 2-pos 5.08 mm",
     stub=5.08)
part("TB2", "Connector:Screw_Terminal_01x02", "FAN", "actuators", (122 * g, 38 * g), {"1": "FAN_POS", "2": "GND"},
     fp=FP["TB"], mpn="KF301-2P", desc="Screw terminal 2-pos 5.08 mm", stub=5.08)
part("M1", "Motor:Fan", "12 V fan", "actuators", (140 * g, 38 * g), {"1": "FAN_POS", "2": "GND"},
     desc="12 V DC brushless fan, < 0.2 A", board=False, stub=5.08)
part("D2", "Device:D", "1N4007", "actuators", (152 * g, 38 * g), {"1": "FAN_POS", "2": "GND"}, rot=270,
     fp=FP["D"], mpn="1N4007", mfr="onsemi / Vishay", desc="Flyback diode across the fan, 1 A 1000 V DO-41", stub=5.08)
leds = [("LIGHT", "P9", "LED1", [("R7", "R", "150"), ("R8", "G", "68"), ("R9", "B", "68")], (14, 60)),
        ("AC", "P10", "LED2", [("R10", "R", "150"), ("R11", "G", "68"), ("R12", "B", "68")], (14, 84)),
        ("STATUS", "P11", "LED3", [("R13", "R", "150"), ("R14", "G", "68"), ("R15", "B", "68")], (86, 60))]
for grp, conn, led, rs, (x0, y0) in leds:
    for k, (rref, ch, val) in enumerate(rs):
        part(rref, "Device:R", val, "actuators", ((x0 + 6) * g, (y0 + 5 * k) * g),
             {"1": f"{grp}_{ch}_LED", "2": f"{grp}_{ch}"}, rot=270, fp=FP["R"], mpn=f"MFR-25FBF52-{val}R",
             mfr="Yageo", desc=f"Metal film {val} ohm 1 % 1/4 W, {grp.lower()} LED {ch}", stub=5.08)
    if grp == "LIGHT":
        part(conn, "Connector_Generic:Conn_01x04", "LIGHT LED", "actuators", ((x0 + 28) * g, (y0 + 4) * g),
             {"1": "LIGHT_R_LED", "2": "LIGHT_G_LED", "3": "LIGHT_B_LED", "4": "GND"}, fp=hdr(4),
             desc="Pin header 1x4 2.54 mm", stub=5.08)
        part(led, "room101:HW-478_RGB_Module", "HW-478 RGB module", "actuators", ((x0 + 46) * g, (y0 + 4) * g),
             {"1": "LIGHT_R_LED", "2": "LIGHT_G_LED", "3": "LIGHT_B_LED", "4": "GND"},
             desc="RGB LED module, common cathode (room light)", board=False, stub=5.08)
    else:
        part(conn, "Connector_Generic:Conn_01x04", f"{grp} LED", "actuators", ((x0 + 28) * g, (y0 + 4) * g),
             {"1": f"{grp}_R_LED", "2": "GND", "3": f"{grp}_G_LED", "4": f"{grp}_B_LED"}, fp=hdr(4),
             desc="Pin header 1x4 2.54 mm", stub=5.08)
        part(led, "Device:LED_RKGB", "RGB LED 5 mm CC", "actuators", ((x0 + 46) * g, (y0 + 4) * g),
             {"1": f"{grp}_R_LED", "2": "GND", "3": f"{grp}_G_LED", "4": f"{grp}_B_LED"},
             desc=f"5 mm RGB LED, common cathode, legs R-K-G-B ({grp.lower()})", board=False, stub=5.08)

# ---- sheet 6: edge node
part("W1", "room101:Cable_USB-A_USB-C", "USB-A to USB-C cable", "edge", (40 * g, 30 * g),
     {"1": "PI_VBUS", "2": "PI_GND", "3": "PI_VBUS", "4": "PI_GND"}, desc="USB-A to USB-C cable, 3 A, <= 1 m",
     board=False, stub=5.08)
part("A1", "room101:RaspberryPi_4B", "Raspberry Pi 4 Model B", "edge", (80 * g, 30 * g),
     {"1": "PI_VBUS", "2": "PI_GND"}, mpn="SC0193/4GB", mfr="Raspberry Pi Ltd",
     desc="Edge brain: MQTT broker, BLE gateway, AI models, dashboard", board=False, stub=5.08)

# ------------------------------------------------------------------ placement (grid units of 2.54 mm)
POS = {
    # power
    "PB1": (24, 22), "J1": (56, 20), "X4": (72, 20), "F1": (86, 18), "C1": (108, 20), "D3": (124, 20),
    "C3": (140, 20), "P1": (22, 58), "U1": (54, 58), "C2": (80, 58),
    "H1": (110, 54), "H2": (120, 54), "H3": (130, 54), "H4": (140, 54),
    # mcu
    "U2": (80, 50), "X1": (30, 50), "X2": (136, 50),
    # sensors
    "P3": (20, 20), "U4": (40, 20), "P4": (60, 20), "U5": (80, 20), "P5": (100, 20), "U6": (120, 20),
    "X3": (20, 48), "U3": (42, 48), "P6": (76, 48), "U8": (96, 48),
    "P7": (20, 76), "U7": (40, 76), "R1": (64, 72), "R2": (76, 78), "R3": (92, 72), "R4": (104, 78),
    # actuators
    "R5": (20, 20), "R6": (30, 28), "Q1": (40, 20), "JP1": (58, 20), "P8": (84, 20), "K1": (108, 22),
    "TB1": (140, 20), "TB2": (110, 38), "M1": (126, 38), "D2": (138, 38),
    "R7": (20, 60), "R8": (20, 64), "R9": (20, 68), "P9": (40, 64), "LED1": (58, 64),
    "R10": (20, 80), "R11": (20, 84), "R12": (20, 88), "P10": (40, 84), "LED2": (58, 84),
    "R13": (88, 60), "R14": (88, 64), "R15": (88, 68), "P11": (108, 64), "LED3": (126, 64),
    # edge
    "W1": (40, 30), "A1": (84, 30),
}
TPOS = {"JP1": ((-2.54, -5.08, "right"), (2.54, -5.08, "left")), "Q1": ((5.08, -1.27, "left"), (5.08, 1.27, "left")),
        "M1": ((5.08, -1.27, "left"), (5.08, 1.27, "left"))}
for _p in PARTS:
    if _p["ref"] in POS:
        _p["at"] = (POS[_p["ref"]][0] * g, POS[_p["ref"]][1] * g)
    if _p["ref"] in TPOS:
        _p["tpos"] = TPOS[_p["ref"]]

# Straight-through harnesses: (board connector, pin) <-> (module, pin). A Dupont cable or a socket cannot
# swap conductors, so each pair must be the same net.
HARNESS = (
    [(("X1", str(i)), ("U2", f"J1-{i}")) for i in range(1, 23)] +
    [(("X2", str(i)), ("U2", f"J3-{i}")) for i in range(1, 23)] +
    [(("X3", str(i)), ("U3", str(i))) for i in range(1, 7)] +
    [(("X4", str(i)), ("J1", str(i))) for i in range(1, 5)] +
    [(("X4", "1"), ("PB1", "1")), (("X4", "2"), ("PB1", "2")), (("X4", "3"), ("PB1", "3")), (("X4", "4"), ("PB1", "4"))] +
    [(("P1", "1"), ("U1", "1")), (("P1", "2"), ("U1", "2")), (("P1", "3"), ("U1", "4")), (("P1", "4"), ("U1", "3"))] +
    [(("P3", str(i)), ("U4", str(i))) for i in range(1, 5)] +
    [(("P4", str(i)), ("U5", str(i))) for i in range(1, 6)] +
    [(("P5", str(i)), ("U6", str(i))) for i in range(1, 5)] +
    [(("P6", str(i)), ("U8", str(i))) for i in range(1, 4)] +
    [(("P7", str(i)), ("U7", str(i))) for i in range(1, 5)] +
    [(("P8", str(i)), ("K1", str(i))) for i in range(1, 4)] +
    [(("TB1", "1"), ("K1", "4")), (("TB1", "2"), ("K1", "5")), (("TB2", "1"), ("M1", "1")), (("TB2", "2"), ("M1", "2"))] +
    [(("P9", str(i)), ("LED1", str(i))) for i in range(1, 5)] +
    [(("P10", str(i)), ("LED2", str(i))) for i in range(1, 5)] +
    [(("P11", str(i)), ("LED3", str(i))) for i in range(1, 5)] +
    [(("W1", "1"), ("PB1", "5")), (("W1", "2"), ("PB1", "8")), (("W1", "3"), ("A1", "1")), (("W1", "4"), ("A1", "2"))]
)
PWR_FLAGS = [("F1", "2"), ("D3", "1")]   # +5V (after the fuse), +5V_ESP: no power-output pin drives them

# ------------------------------------------------------------------ nets (derived) and checks
NETS = {}
for p in PARTS:
    for pin, net in p["nets"].items():
        if net != "NC":
            NETS.setdefault(net, []).append(f"{p['ref']}.{pin}")


def net_sheets():
    out = {}
    for p in PARTS:
        for pin, net in p["nets"].items():
            out.setdefault(net, set()).add(p["sheet"])
    return out


# ------------------------------------------------------------------ writer
class Sheet:
    def __init__(self, name, title, page):
        self.name, self.title, self.page = name, title, page
        self.items, self.libs, self.npwr = [], {}, 0
        self.uuid = uid("sheet", name) if name != "root" else ROOT
        self.path = f"/{ROOT}" if name == "root" else f"/{ROOT}/{uid('sheet-symbol', name)}"

    def use(self, lib_id):
        sx, pins = symbol(lib_id)
        self.libs[lib_id] = sx
        return pins

    def wire(self, a, b):
        self.items.append([S("wire"), [S("pts"), [S("xy"), a[0], a[1]], [S("xy"), b[0], b[1]]],
                           [S("stroke"), [S("width"), 0], [S("type"), S("default")]], [S("uuid"), uid("w", self.name, a, b)]])

    def text(self, s, at, size=1.27, bold=False, justify=None):
        justify = justify or ("left top" if "\n" in s else "left bottom")
        self.items.append([S("text"), s, [S("at"), at[0], at[1], 0],
                           effects(size, justify, bold=bold), [S("uuid"), uid("t", self.name, s[:40], at)]])

    def rect(self, a, b, dash=True):
        self.items.append([S("rectangle"), [S("start"), a[0], a[1]], [S("end"), b[0], b[1]],
                           [S("stroke"), [S("width"), 0], [S("type"), S("dash" if dash else "default")]],
                           [S("fill"), [S("type"), S("none")]], [S("uuid"), uid("r", self.name, a, b)]])

    def block(self, a, b, title):
        self.rect(a, b)
        self.text(title, (a[0] + 1.27, a[1] + 2.54), 1.778, bold=True)

    def polyline(self, pts, dash=True):
        self.items.append([S("polyline"), [S("pts")] + [[S("xy"), x, y] for x, y in pts],
                           [S("stroke"), [S("width"), 0.3], [S("type"), S("dash" if dash else "default")]],
                           [S("uuid"), uid("pl", self.name, pts)]])

    def label(self, net, at, d, glob, shape="passive"):
        ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
        just = "left" if ang in (0, 90) else "right"
        if glob:
            self.items.append([S("global_label"), net, [S("shape"), S(shape)], [S("at"), at[0], at[1], ang],
                               [S("fields_autoplaced")], effects(justify=just), [S("uuid"), uid("gl", self.name, net, at)],
                               [S("property"), "Intersheetrefs", "${INTERSHEET_REFS}", [S("at"), at[0], at[1], ang],
                                effects(justify=just, hide=True)]])
        else:
            self.items.append([S("label"), net, [S("at"), at[0], at[1], ang], [S("fields_autoplaced")],
                               effects(justify=just + " bottom"), [S("uuid"), uid("l", self.name, net, at)]])

    def place(self, lib_id, ref, value, at, rot=0, mirror=False, fields=(), hide_ref=False, in_bom=True,
              on_board=True, tpos=None, extra_props=()):
        pins = self.use(lib_id)
        sx, _ = symbol(lib_id)
        u = uid("sym", self.name, ref)
        props = []
        # field placement
        if isinstance(tpos, tuple):
            (rx, ry, rj), (vx, vy, vj) = tpos
            rpos, vpos = (at[0] + rx, at[1] + ry), (at[0] + vx, at[1] + vy)
        elif tpos == "right":
            rpos, vpos, rj, vj = (at[0] + 3.81, at[1] - 1.27), (at[0] + 3.81, at[1] + 1.27), "left", "left"
        elif tpos == "above":
            rpos, vpos, rj, vj = (at[0], at[1] - 2.54), (at[0], at[1] + 2.54), None, None
        else:
            def lp(key):
                for pr in sx:
                    if isinstance(pr, list) and pr and pr[0] == S("property") and pr[1] == key:
                        a = [e for e in pr if isinstance(e, list) and e[0] == S("at")][0]
                        return xform(at, rot, mirror, float(a[1]), float(a[2]))
                return at
            rpos, vpos, rj, vj = lp("Reference"), lp("Value"), "left", "left"
        fa = 90 if rot in (90, 270) else 0     # KiCad shows field text rotated with the symbol; undo it
        props.append([S("property"), "Reference", ref, [S("at"), rpos[0], rpos[1], fa],
                      effects(justify=rj, hide=hide_ref, bold=not hide_ref)])
        props.append([S("property"), "Value", value, [S("at"), vpos[0], vpos[1], fa], effects(justify=vj)])
        for k, v in fields:
            props.append([S("property"), k, v, [S("at"), at[0], at[1], 0], effects(hide=True)])
        inst = [S("symbol"), [S("lib_id"), lib_id], [S("at"), at[0], at[1], rot]]
        if mirror:
            inst.append([S("mirror"), S("y")])
        inst += [[S("unit"), 1], [S("in_bom"), S("yes" if in_bom else "no")],
                 [S("on_board"), S("yes" if on_board else "no")], [S("dnp"), S("no")], [S("uuid"), u]] + props
        inst += [[S("pin"), n, [S("uuid"), uid("pin", self.name, ref, n)]] for n in pins]
        inst.append([S("instances"), [S("project"), PROJECT, [S("path"), self.path, [S("reference"), ref], [S("unit"), 1]]]])
        self.items.append(inst)
        return {n: (xform(at, rot, mirror, d["x"], d["y"]), outward(rot, mirror, d["angle"]), d) for n, d in pins.items()}

    def power(self, net, at, d):
        lib_id = POWER_NETS[net]
        if net in DOWN_POWER:
            rot = {(0, 1): 0, (1, 0): 90, (-1, 0): 270, (0, -1): 180}[d]
        else:
            rot = {(0, -1): 0, (-1, 0): 90, (1, 0): 270, (0, 1): 180}[d]
        self.npwr += 1
        ref = f"#PWR{self.page}{self.npwr:02d}"
        vpos = (at[0] + d[0] * 5.08, at[1] + d[1] * 5.08 + (0.6 if d[1] == 0 else 0))
        pins = self.use(lib_id)
        u = uid("pwr", self.name, ref)
        jus = "left" if d[0] > 0 else ("right" if d[0] < 0 else None)
        self.items.append([S("symbol"), [S("lib_id"), lib_id], [S("at"), at[0], at[1], rot], [S("unit"), 1],
                           [S("in_bom"), S("yes")], [S("on_board"), S("yes")], [S("dnp"), S("no")], [S("uuid"), u],
                           [S("property"), "Reference", ref, [S("at"), at[0], at[1], 0], effects(hide=True)],
                           [S("property"), "Value", net, [S("at"), vpos[0], vpos[1], 0], effects(justify=jus)],
                           [S("property"), "Footprint", "", [S("at"), at[0], at[1], 0], effects(hide=True)],
                           [S("property"), "Datasheet", "", [S("at"), at[0], at[1], 0], effects(hide=True)]] +
                          [[S("pin"), n, [S("uuid"), uid("ppin", self.name, ref, n)]] for n in pins] +
                          [[S("instances"), [S("project"), PROJECT, [S("path"), self.path, [S("reference"), ref], [S("unit"), 1]]]]])

    def flag(self, at, d):
        self.npwr += 1
        ref = f"#FLG{self.page}{self.npwr:02d}"
        pins = self.use("power:PWR_FLAG")
        rot = {(0, -1): 0, (-1, 0): 90, (1, 0): 270, (0, 1): 180}[d]
        self.items.append([S("symbol"), [S("lib_id"), "power:PWR_FLAG"], [S("at"), at[0], at[1], rot], [S("unit"), 1],
                           [S("in_bom"), S("yes")], [S("on_board"), S("yes")], [S("dnp"), S("no")],
                           [S("uuid"), uid("flg", self.name, ref)],
                           [S("property"), "Reference", ref, [S("at"), at[0], at[1], 0], effects(hide=True)],
                           [S("property"), "Value", "PWR_FLAG", [S("at"), at[0] + 1.27, at[1] - 3.81, 0],
                            effects(justify="left")],
                           [S("property"), "Footprint", "", [S("at"), at[0], at[1], 0], effects(hide=True)],
                           [S("property"), "Datasheet", "", [S("at"), at[0], at[1], 0], effects(hide=True)]] +
                          [[S("pin"), n, [S("uuid"), uid("fpin", self.name, ref, n)]] for n in pins] +
                          [[S("instances"), [S("project"), PROJECT, [S("path"), self.path, [S("reference"), ref], [S("unit"), 1]]]]])

    def no_connect(self, at):
        self.items.append([S("no_connect"), [S("at"), at[0], at[1]], [S("uuid"), uid("nc", self.name, at)]])

    def sexp(self, root_extra=()):
        tb = [S("title_block"), [S("title"), "Room 101 node: " + self.title.split(":")[0]], [S("date"), DATE],
              [S("rev"), REV], [S("company"), "KDU FYP: Smart Building"],
              [S("comment"), 1, "R. V. Rathnayaka (D/BCE/23/0011)"],
              [S("comment"), 2, "Perfboard layout: docs/wiring/room101-solder-board.html"],
              [S("comment"), 3, "Source: docs/wiring/kicad/room101_sch.py (generated)"]]
        body = [S("kicad_sch"), [S("version"), 20230121], [S("generator"), S("eeschema")], [S("uuid"), self.uuid],
                [S("paper"), "A3"], tb, [S("lib_symbols")] + list(self.libs.values())] + self.items + list(root_extra)
        return body


TWO_PIN = {"Device:R": False, "Device:C": False, "Device:C_Polarized": False, "Device:Polyfuse": False,
           "Device:D": True, "Device:D_Schottky": True}   # True: drawn horizontally at rotation 0


def shape_for(pin_type):
    return {"output": "output", "input": "input", "bidirectional": "bidirectional", "power_out": "output",
            "power_in": "input"}.get(pin_type, "passive")


def build():
    sheets = {name: Sheet(name, title, page) for name, title, page in SHEETS}
    root = Sheet("root", "system overview", 1)
    flags = {(r, n) for r, n in PWR_FLAGS}
    placed = {}
    for p in PARTS:
        sh = sheets[p["sheet"]]
        fields = [("Footprint", p["fp"]), ("Datasheet", "~"), ("Manufacturer", p["mfr"]), ("MPN", p["mpn"]),
                  ("Description", p["desc"]), ("Fitted", "on the carrier board" if p["board"] else "off-board module / harness")]
        tpos = p["tpos"]
        if tpos is None and p["lib_id"] in TWO_PIN:
            horiz = (p["rot"] in (90, 270)) != TWO_PIN[p["lib_id"]]
            tpos = "above" if horiz else "right"
        pins = sh.place(p["lib_id"], p["ref"], p["value"], p["at"], p["rot"], p["mirror"], fields,
                        on_board=p["board"], tpos=tpos)
        placed[p["ref"]] = pins
        for pin, ((x, y), d, info) in pins.items():
            net = p["nets"].get(pin)
            if net is None:
                if p["nets"]:
                    raise SystemExit(f"{p['ref']} pin {pin} ({info['name']}) has no net")
                continue
            if net == "NC":
                sh.no_connect((x, y))
                continue
            L = p["stub"]
            end = (round(x + d[0] * L, 4), round(y + d[1] * L, 4))
            sh.wire((x, y), end)
            if net in POWER_NETS and d[1] != 0:
                sh.power(net, end, d)
            elif net in POWER_NETS:   # side-by-side pins: a global label of the power net's name joins it
                sh.label(net, end, d, glob=True, shape="passive")
            else:
                # global labels everywhere: one look, and adjacent pins never collide (local label text sits
                # above its wire, inside the box of a global label one pin higher)
                sh.label(net, end, d, glob=True, shape=shape_for(info["type"]))
            if (p["ref"], pin) in flags:
                sh.flag(end, (-d[0], -d[1]) if d[1] else (0, -1))
    notes(sheets, root)
    return sheets, root


def notes(sheets, root):
    T = 1.27
    pw = sheets["power"]
    pw.block((8 * g, 8 * g), (98 * g, 42 * g), "USB power entry (power bank port 1)")
    pw.block((98 * g, 8 * g), (156 * g, 42 * g), "5 V rail, bulk capacitor, ESP32 feed")
    pw.block((8 * g, 46 * g), (98 * g, 72 * g), "12 V fan supply (boost)")
    pw.block((98 * g, 46 * g), (156 * g, 62 * g), "Mounting holes (board corners)")
    pw.text("PB1 port 2 (PI_VBUS, PI_GND) feeds the Raspberry Pi on sheet 6. The bank gives 5 V, 3 A\n"
            "in total over both ports. F1 protects the board; the Pi is on its own port.\n"
            "D3 stops the ESP32's USB 5 V flowing back into the rail while it is being flashed.\n"
            "Set U1 to 12.0 V on the bench before its output is connected: C2 is rated 25 V.", (8 * g, 78 * g), T)
    pw.text("5 V rail budget, typical / peak:\n"
            "  ESP32-S3 with Wi-Fi 0.10 / 0.35 A, MQ-135 heater 0.15 A, relay coil 0.07 A,\n"
            "  PIR + I2C sensors + OLED < 0.03 A, nine LED channels up to 0.06 A,\n"
            "  fan via U1: 0.2 A x 12 V / 5 V / 0.85 = 0.56 A.\n"
            "  Board about 0.5 A typical, 1.2 A peak (F1 holds 1.6 A). Pi 4B on port 2: 0.6 / 1.3 A.\n"
            "  Both ports together stay under the bank's 3 A.", (8 * g, 90 * g), T)
    mc = sheets["mcu"]
    mc.text("X1 and X2 are 10 holes (25.4 mm) apart. U2 pin names are the DevKitC-1 v1.0 header labels;\n"
            "pin numbers are header-pin (J1-1 ... J3-22). Unused pins join only socket and module (U2_ labels).\n"
            "Strapping pins GPIO0, GPIO3, GPIO45 and GPIO46 stay unconnected, so the board always boots\n"
            "normally. GPIO48 drives the on-board RGB LED (link state). GPIO19/20 are USB-OTG, GPIO43/44 the\n"
            "USB-UART used for flashing. 3V3 comes from the DevKit's LDO: sensors and OLED take about 25 mA,\n"
            "the nine LED channels up to 61 mA more when all are on (GPIO current comes from 3V3).",
            (8 * g, 86 * g), T)
    se = sheets["sensors"]
    se.block((8 * g, 8 * g), (130 * g, 32 * g), "I2C bus at 3.3 V: GPIO8 = SCL, GPIO9 = SDA")
    se.block((8 * g, 36 * g), (130 * g, 60 * g), "Fan-supply monitor and motion")
    se.block((8 * g, 64 * g), (130 * g, 92 * g), "Air quality: MQ-135 outputs scaled from 5 V to 3.3 V")
    se.text("I2C addresses\n  BH1750  0x23\n  OLED    0x3C\n  INA219  0x40\n  BME280  0x76\n\n"
            "Pull-ups are on the modules\n(4.7-10 k each; four in\nparallel 1.6-2.5 k, 1.3-2.1 mA,\n"
            "under the 3 mA I2C limit).\nNo extra pull-ups.\n\n"
            "INA219 sits on the 12 V\nhigh side of the fan:\nVIN+ from U1, VIN- to the\nrelay COM (sheet 5).",
            (133 * g, 12 * g), T)
    se.text("MQ_AO_DIV = 5.0 V x 15k / (10k + 15k) = 3.0 V max at GPIO1 (ADC, 11 dB); the edge brain\n"
            "multiplies by MQ135_DIVIDER = 25/15. MQ_DO_DIV = 5.0 V x 22k / (10k + 22k) = 3.44 V high\n"
            "at GPIO2 (logic high > 2.5 V). PIR OUT is already 3.3 V.", (8 * g, 96 * g), T)
    ac = sheets["actuators"]
    ac.block((8 * g, 8 * g), (150 * g, 46 * g), "Fan relay: driver, option jumper, CW-020, fan, flyback diode")
    ac.block((8 * g, 52 * g), (150 * g, 94 * g), "RGB indicators, common cathode (light, AC, status)")
    ac.text("JP1: do the relay test, then fit the cap. Module on when IN is low: cap 2-3 (option A, Q1 pulls IN\n"
            "low when GPIO10 is high). Module on when IN is high: cap 1-2 (option B, GPIO10 drives IN).\n"
            "GPIO10 high = fan on in both. Q1 base current (3.3 - 0.7) V / 1k = 2.6 mA; R6 holds Q1 off at reset.\n"
            "LED current at 3.3 V: red (Vf 2.0 V) / 150R = 8.7 mA; green, blue (Vf 2.9-3.0 V) / 68R = 4-6 mA.\n"
            "D2 clamps the fan's turn-off spike. The fan runs only through the relay's NO contact.",
            (8 * g, 98 * g), T)
    ed = sheets["edge"]
    ed.block((14 * g, 14 * g), (112 * g, 46 * g), "Edge node supply (power bank port 2, sheet 2)")
    ed.text("No wire runs between the Raspberry Pi and the carrier board; they share only the power bank.\n"
            "Data: Wi-Fi MQTT (sb/v1/room/f2_office_a/...) to Mosquitto on the Pi, and BLE as the second link.\n"
            "Flashing: a PC on the DevKit's USB-UART port (Arduino IDE or arduino-cli).\n"
            "The Pi 4B is specified for 5.1 V / 3 A. On a 5 V bank port, check under load that\n"
            "vcgencmd get_throttled reads 0x0 (no under-voltage); use a short 3 A cable.",
            (14 * g, 52 * g), T)
    ed.polyline([(112 * g, 30 * g), (148 * g, 30 * g)])
    ed.text("Wi-Fi 2.4 GHz (MQTT) and BLE 5.0\nto U2 ESP32-S3 on sheet 3", (114 * g, 27 * g), T)
    # root: sheet symbols as the block diagram
    for i, (name, title, page) in enumerate(SHEETS):
        x, y = (10 + (i % 3) * 50) * g, (12 + (i // 3) * 28) * g
        w, h = 44 * g, 20 * g
        su = uid("sheet-symbol", name)
        root.items.append([S("sheet"), [S("at"), x, y], [S("size"), w, h], [S("fields_autoplaced")],
                           [S("stroke"), [S("width"), 0.1524], [S("type"), S("solid")]],
                           [S("fill"), [S("color"), 0, 0, 0, 0.0]], [S("uuid"), su],
                           [S("property"), "Sheetname", title.split(":")[0], [S("at"), x, y - 0.7112, 0],
                            effects(justify="left bottom")],
                           [S("property"), "Sheetfile", f"{name}.kicad_sch", [S("at"), x, y + h + 0.5938, 0],
                            effects(justify="left top")],
                           [S("instances"), [S("project"), PROJECT, [S("path"), f"/{ROOT}", [S("page"), str(page)]]]]])
        root.text(SHEET_SUMMARY[name], (x + 2.54, y + 3.81), T, justify="left top")
    root.text("Room 101 node, hardware rev F", (10 * g, 70 * g), 3.0, bold=True)
    root.text(
        "Power: Baseus PPADM205 power bank. Port 1: USB-A plug board, F1, +5V rail: ESP32 (through D3), sensors,\n"
        "relay, MQ-135 heater, and the MT3608 boost (+12V fan supply). Port 2: USB-A to USB-C cable, Raspberry Pi 4B.\n"
        "Control: the ESP32-S3 reads BME280, BH1750, INA219, PIR and MQ-135, drives the fan relay and three RGB\n"
        "LEDs, shows status on the OLED, and talks to the Pi over Wi-Fi (MQTT) and BLE. The Pi runs the broker,\n"
        "the edge brain, the AI models, the digital twin and the dashboard.\n\n"
        "Conventions: every net is named. Global labels cross sheets; power symbols and labels of the same\n"
        "name are one net. Parts whose Fitted field says off-board plug into the board's headers and sockets.\n"
        "Designators match the parts list and the perfboard layout. Firmware room101-2026.11.30 (PIN_ defines).\n\n"
        "Revision E: relay on GPIO10 direct, 5 V from USB. Revision F: power bank, D3/C3 ESP32 feed, F1 fuse,\n"
        "MT3608 12 V fan supply, INA219 on the fan supply, Q1 driver with JP1 option jumper for the CW-020,\n"
        "mounting holes.", (10 * g, 74 * g), T)


SHEET_SUMMARY = {
    "power": "Power bank PB1, USB entry J1/X4,\nF1, C1, D3, C3, MT3608 U1 (P1), C2,\nmounting holes H1-H4",
    "mcu": "ESP32-S3-DevKitC-1 U2\non sockets X1 (J1) and X2 (J3)",
    "sensors": "BME280 U4, BH1750 U5, OLED U6,\nINA219 U3 (X3), PIR U8, MQ-135 U7,\ndividers R1-R4",
    "actuators": "Q1, R5, R6, JP1, relay K1 (P8),\nTB1, TB2, fan M1, D2,\nLED1-LED3 (P9-P11), R7-R15",
    "edge": "Raspberry Pi 4B A1,\nUSB-A to USB-C cable W1",
}


def bom_rows():
    """Grouped bill of materials: identical parts share a line."""
    groups = {}
    for p in PARTS:
        key = (p["lib_id"], p["value"], p["mpn"], p["fp"], p["board"], p["desc"] if not p["mpn"] else "")
        groups.setdefault(key, []).append(p)
    rows = []
    for (lib_id, value, mpn, fp, board, _), ps in groups.items():
        refs = sorted((q["ref"] for q in ps), key=lambda s: (s.rstrip("0123456789"), int("0" + "".join(c for c in s if c.isdigit()))))
        rows.append(dict(refs=", ".join(refs), qty=len(ps), value=value, description=ps[0]["desc"],
                         manufacturer=ps[0]["mfr"], mpn=mpn, footprint=fp,
                         fitted="carrier board" if board else "off-board module / harness", sheet=ps[0]["sheet"]))
    order = {"power": 0, "mcu": 1, "sensors": 2, "actuators": 3, "edge": 4}
    rows.sort(key=lambda r_: (order[r_["sheet"]], r_["refs"]))
    return rows


def write_bom(path):
    import csv
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["refs", "qty", "value", "description", "manufacturer", "mpn", "footprint",
                                          "fitted", "sheet"])
        w.writeheader()
        for row in bom_rows():
            w.writerow(row)


def write():
    sheets, root = build()
    os.makedirs(OUT, exist_ok=True)
    for name, sh in sheets.items():
        with open(os.path.join(OUT, f"{name}.kicad_sch"), "w", encoding="utf-8") as f:
            f.write(dump(sh.sexp()) + "\n")
    root_body = root.sexp(root_extra=[[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]]])
    with open(os.path.join(OUT, f"{PROJECT}.kicad_sch"), "w", encoding="utf-8") as f:
        f.write(dump(root_body) + "\n")
    # project library with the custom symbols, and the tables that point at it
    lib = [S("kicad_symbol_lib"), [S("version"), 20220914], [S("generator"), S("room101_sch")]]
    for lib_id, (sx, _) in CUSTOM.items():
        c = [e for e in sx]
        c[1] = lib_id.split(":", 1)[1]
        lib.append(c)
    with open(os.path.join(OUT, "room101.kicad_sym"), "w", encoding="utf-8") as f:
        f.write(dump(lib) + "\n")
    with open(os.path.join(OUT, "sym-lib-table"), "w") as f:
        f.write('(sym_lib_table\n  (lib (name "room101")(type "KiCad")(uri "${KIPRJMOD}/room101.kicad_sym")(options "")'
                '(descr "Room 101 modules"))\n)\n')
    with open(os.path.join(OUT, f"{PROJECT}.kicad_pro"), "w") as f:
        json.dump({"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1},
                   "sheets": [[ROOT, "Root"]] + [[uid("sheet-symbol", n), t.split(":")[0]] for n, t, _ in SHEETS]},
                  f, indent=2)
    write_bom(os.path.join(OUT, f"{PROJECT}-bom.csv"))
    return sheets


if __name__ == "__main__":
    write()
    print(f"{len(PARTS)} parts, {len(NETS)} nets -> {OUT}")
