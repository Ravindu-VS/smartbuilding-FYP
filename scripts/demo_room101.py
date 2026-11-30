#!/usr/bin/env python3
"""
Guided demo of the real Room 101 board, paced for filming the prototype (standard library only).

Run it on the laptop (same Wi-Fi as the Pi) or on the Pi itself, and keep the console beside the camera:

    python scripts/demo_room101.py                         # finds the Pi as smartbuilding-pi.local
    python scripts/demo_room101.py --pi 192.168.8.119      # or give its address
    python scripts/demo_room101.py --slow 1.5              # every step 50 % longer

Each step prints what to point the camera at, drives the board through the normal manual-override API, waits
for the board to report the change back, and prints CONFIRMED (or NOT CONFIRMED) from the board's own report.
Steps: live sensors -> presence (wave at the PIR) -> manual mode -> light ON/DIM/OFF -> fan relay ON/OFF ->
back to the AI, with its decision and reasoning. (The rev F board has no damper servo, so none is shown.) The override is always cleared at
the end, also on Ctrl+C. Open the dashboard (address printed at the start) to screen-record the same run.
"""
from __future__ import annotations

import argparse
import json
import socket
import sys
import time
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = ""
HW = ""
SLOW = 1.0
UNCONFIRMED: list = []


def get(path, timeout=10):
    with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
        return json.loads(r.read())


def post(path, body, timeout=10):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def room():
    for r in get("/api/rooms/current-state")["rooms"]:
        if r["room_id"] == HW:
            return r
    raise RuntimeError("board room not found")


def banner(n, title, look):
    print("\n" + "=" * 70)
    print(f" STEP {n}: {title}")
    print(f" LOOK AT: {look}")
    print("=" * 70, flush=True)


def line(r):
    s, ds, ai = r["sensors"], r.get("device_state") or {}, r.get("ai") or {}
    pm = r.get("power_measurement") or {}
    pres = r.get("presence") or {}
    pir = pres.get("pir_motion") if isinstance(pres, dict) else pres
    fused = pres.get("fused_presence") if isinstance(pres, dict) else pres
    return (f"  {s.get('Temperature', 0):5.1f} C  {s.get('Humidity', 0):4.1f} %RH  {s.get('Light', 0):6.1f} lux  "
            f"air(MQ-135) {s.get('MQ135_adc_mV')} mV  PIR {'MOTION' if pir else 'still'}  presence {'YES' if fused else 'no'}  P(occ) {ai.get('occupancy_probability')}  "
            f"| fan {'ON' if ds.get('fan_on') else 'OFF'}  light {ds.get('light_level')}  "
            f"status LED {ds.get('status_led')}  AC LED {ds.get('ac_led')}  | {pm.get('current_mA', 0):.0f} mA")


def watch(seconds):
    end = time.time() + seconds * SLOW
    while time.time() < end:
        print(line(room()), flush=True)
        time.sleep(3)


def wait_for(pred, timeout=15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = room()
        if pred(r.get("device_state") or {}):
            return r, True
        time.sleep(0.5)
    return room(), False


def drive(fan, light, servo, what, pred, hold):
    post("/api/hardware/override", {"room_id": HW, "fan_speed": fan, "light_level": light, "servo_angle": servo,
                                    "minutes": 10, "reason": f"demo: {what}"})
    t0 = time.time()
    r, ok = wait_for(pred)
    if not ok:
        UNCONFIRMED.append(what)
    print(f"  -> {what}: {'CONFIRMED by the board' if ok else 'NOT CONFIRMED'} after {time.time() - t0:.1f} s")
    print(line(r), flush=True)
    time.sleep(max(0.0, hold * SLOW - 3))


def find_base(pi):
    for host in ([pi] if pi else ["smartbuilding-pi.local", "192.168.8.119", "127.0.0.1"]):
        try:
            socket.getaddrinfo(host, 8001)
            url = f"http://{host}:8001"
            urllib.request.urlopen(url + "/health", timeout=4).read()
            return url
        except Exception:
            continue
    sys.exit("Cannot reach the edge brain. Is the Pi on, and is this computer on the same Wi-Fi? Try --pi <address>.")


def main():
    global BASE, HW, SLOW
    ap = argparse.ArgumentParser()
    ap.add_argument("--pi", help="Pi address (default: smartbuilding-pi.local, then 192.168.8.119)")
    ap.add_argument("--slow", type=float, default=1.0, help="multiply every pause (1.5 = 50 %% longer)")
    ap.add_argument("--no-pause", action="store_true", help="do not wait for Enter before starting")
    a = ap.parse_args()
    SLOW = max(0.3, a.slow)
    BASE = find_base(a.pi)
    h = get("/health")
    hw = h["hardware"]
    HW = hw["room_id"]
    ble = get("/api/hardware/ble")
    print(f"Edge brain: {BASE}   dashboard: {BASE}/")
    print(f"Board: {hw['room_name']} ({HW}), {hw['state']}, real board {hw['real_board']}, "
          f"a reading every {hw.get('mean_interval_s')} s")
    print(f"Links: Wi-Fi/MQTT {'up' if get('/api/hardware/mqtt').get('connected') else 'down'}, "
          f"Bluetooth LE {'up' if ble.get('connected') else 'not connected'}")
    if not hw["connected"]:
        sys.exit("The board is not connected - power it and wait for it to join Wi-Fi.")
    if not a.no_pause:
        input("\nStart recording, then press Enter to begin the demo... ")

    try:
        banner(1, "Live sensors: temperature, humidity, light, air quality, power", "the sensor board and the console")
        watch(12)

        banner(2, "Occupancy: wave your hand in front of the PIR sensor now", "the PIR sensor; P(occ) rises")
        watch(12)

        banner(3, "Manual control from the dashboard / API", "status LED (MANUAL; WARNING if the room is above 30 C)")
        drive(0, 0, 0, "manual mode, everything off", lambda d: d.get("fan_on") is False and d.get("light_level") == 0, 6)

        banner(4, "Lighting: ON -> DIM -> OFF", "the light LED")
        drive(0, 255, 0, "light ON (100 %)", lambda d: d.get("light_level") == 255, 6)
        drive(0, 102, 0, "light DIM (40 %)", lambda d: d.get("light_level") == 102, 6)
        drive(0, 0, 0, "light OFF", lambda d: d.get("light_level") == 0, 5)

        banner(5, "Fan / AC command: ON -> OFF (confirmed by the board)", "the AC indicator LED and the fan state on the dashboard")
        drive(255, 0, 0, "fan ON (relay closed)", lambda d: d.get("fan_on") is True, 8)
        drive(0, 0, 0, "fan OFF (relay open)", lambda d: d.get("fan_on") is False, 6)

        banner(6, "Back to the AI: it decides from the real readings", "all actuators and the AC indicator LED")
        post("/api/hardware/override", {"room_id": HW, "clear": True})
        r, _ = wait_for(lambda d: True, 2)
        time.sleep(7)
        r = room()
        ctl = r.get("control") or {}
        print(f"  mode {ctl.get('mode')}, controller {ctl.get('controller')}: {ctl.get('reason')}")
        print(f"  light {ctl.get('light_action')}, AC {ctl.get('hvac_action')} at {ctl.get('setpoint_c')} C, "
              f"fan {ctl.get('fan_speed')}, decision verified on the board: {ctl.get('previous_command_verified')}")
        warn = (ctl.get("indicators") or {}).get("warnings") or []
        if warn:
            print(f"  warnings: {', '.join(warn)}")
        watch(12)

        print("\n" + "=" * 70)
        if UNCONFIRMED:
            print(f" DEMO COMPLETE - NOT confirmed by the board: {', '.join(UNCONFIRMED)}")
        else:
            print(" DEMO COMPLETE - every command above was confirmed from the board's own report.")
        print(f" Dashboard: {BASE}/  (the same run is visible live in the 3D twin)")
        print("=" * 70)
    finally:
        try:
            post("/api/hardware/override", {"room_id": HW, "clear": True})
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nstopped; manual control cleared, the AI is back in control")
