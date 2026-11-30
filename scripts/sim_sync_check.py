#!/usr/bin/env python3
"""
Dashboard <-> simulation <-> hardware sync check, run on the Raspberry Pi next to the edge brain (standard library only).

    python3 scripts/sim_sync_check.py      # ~15 s, prints PASS/FAIL per check

Checks the 25 simulated rooms and the hardware twin together: every room present with plausible values and an AI
estimate, the simulation clock advancing, the live stream (what the dashboard draws) and the REST state agreeing room
by room, the floor totals of the 3D twin accounting for every room, and the dashboard page with all its assets loading.
Complements scripts/live_test_room101.py, which tests the real board itself.
"""
import json, re, time, urllib.request
B = "http://127.0.0.1:8001"
R = []
def g(p, t=15):
    with urllib.request.urlopen(B + p, timeout=t) as r:
        b = r.read(); return json.loads(b) if b[:1] in (b"{", b"[") else b
def ck(n, ok, d=""):
    R.append(bool(ok)); print(("PASS" if ok else "FAIL"), n, "·", d)
def sse_frame():
    with urllib.request.urlopen(B + "/api/stream", timeout=20) as s:
        for _ in range(400):
            ln = s.readline()
            if ln.startswith(b"data:") and len(ln) > 200:
                return json.loads(ln[5:])
s1 = g("/api/rooms/current-state"); c1 = s1["clock"]; t1 = time.time()
rooms = {r["room_id"]: r for r in s1["rooms"]}
hw = g("/health")["hardware"]["room_id"]
sim = [k for k in rooms if k != hw]
ck("26 rooms: 25 simulated + 1 hardware twin", len(rooms) == 26 and hw in rooms, f"{len(sim)} sim + {hw}")
temps = [(rooms[k].get("sensors") or {}).get("Temperature") for k in sim]
ck("every simulated room has plausible temperature", all(t is not None and 10 <= t <= 40 for t in temps),
   f"min {min(temps):.1f} max {max(temps):.1f} C")
ck("every room has an AI occupancy estimate", all((r.get("ai") or {}).get("occupancy_probability") is not None for r in rooms.values()),
   "")
time.sleep(10)
s2 = g("/api/rooms/current-state"); c2 = s2["clock"]
def mins(c): h, m, s_ = map(int, c["time"].split(":")); return h * 60 + m + s_ / 60
adv = mins(c2) - mins(c1); exp = c1["speed"] * (time.time() - t1) / 60
ck("simulation clock running at its speed", c2["running"] and adv > 0 and 0.5 * exp <= adv <= 1.5 * exp,
   f"{c1['time']} -> {c2['time']} ({adv:.0f} sim-min, expected ~{exp:.0f} at x{c1['speed']:.0f})")
f = sse_frame()
fr = {r["room_id"]: r for r in f["rooms"]}
ck("stream has the same 26 rooms as REST", set(fr) == set(rooms), f"{len(fr)} in stream")
s3 = g("/api/rooms/current-state"); r3 = {r["room_id"]: r for r in s3["rooms"]}
d = [abs((fr[k].get("sensors") or {}).get("Temperature", 0) - (r3[k].get("sensors") or {}).get("Temperature", 0)) for k in fr]
ck("stream and REST agree on every room (temperature)", max(d) < 0.6, f"max diff {max(d):.2f} C over {len(d)} rooms")
ck("stream and REST clocks agree", abs(mins(f["clock"]) - mins(s3["clock"])) <= c1["speed"] * 5 / 60,
   f"{f['clock']['time']} vs {s3['clock']['time']}")
fl = f.get("floors") or []
n_fl = sum(x.get("simulated_rooms", 0) + len(x.get("hardware_rooms") or []) for x in fl)
hw_fl = [x["floor_id"] for x in fl if hw in (x.get("hardware_rooms") or [])]
ck("3D twin floors account for every room, board room on its floor", n_fl == len(rooms) and hw_fl == [int(hw[1])],
   f"{len(fl)} floors, {n_fl} rooms, {hw} on floor {hw_fl}")
hr = fr[hw]
ck("hardware twin in the stream carries the board's live state", (hr.get("device_state") or {}).get("status_led") is not None
   and g("/health")["hardware"]["real_board"], f"status {hr['device_state'].get('status_led')}, {hr['sensors'].get('Temperature')} C")
ck("scenarios / comparison / meter published", all(f.get(k) is not None for k in ("scenarios", "comparison", "meter")),
   f"meter keys {list((f.get('meter') or {}))[:4]}")
page = g("/").decode(errors="replace")
assets = sorted(set(re.findall(r'(?:src|href)="(/[^"]+\.(?:js|css|svg|png|ico|json|webmanifest))"', page)))
bad = []
for a in assets:
    try:
        urllib.request.urlopen(B + a, timeout=15).read(10)
    except Exception as e:
        bad.append(a)
ck("dashboard page and all its assets load", assets and not bad, f"{len(assets)} assets, failed {bad}")
print(f"{sum(R)}/{len(R)} passed")
raise SystemExit(0 if all(R) else 1)
