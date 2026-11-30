"""SQLite store (migrations, provenance, dedupe, restart) and the MQTT bridge with a local broker."""
import json
import logging
import os
import time

import pytest

from edge.mqtt.mqtt_bridge import MqttBridge, topic, validate_telemetry
from edge.services.store import MIGRATIONS, Store
from tests.conftest import wait_for

ROOM = "f2_office_a"


def test_migrations_apply_once_and_survive_restart(tmp_path):
    p = str(tmp_path / "e.sqlite3")
    s = Store(p)
    assert s.applied == [m[0] for m in MIGRATIONS] and s.schema_version() == MIGRATIONS[-1][0]
    assert s.add_reading("2026-10-23T10:00:00", ROOM, "room101_measured", {"temperature_c": 27.0}, msg_id="m1")
    assert not s.add_reading("2026-10-23T10:00:00", ROOM, "room101_measured", {"temperature_c": 27.0}, msg_id="m1")
    s.close()
    s2 = Store(p)
    assert s2.applied == [] and s2.summary()["tables"]["readings"] == 1
    with pytest.raises(ValueError):
        s2.add_reading("t", ROOM, "prediction", {})       # a prediction is never stored as a reading


def test_history_and_commands(tmp_path):
    s = Store(str(tmp_path / "e.sqlite3"))
    s.add_snapshots([{"ts": f"2026-10-23T10:0{i}:00", "room_id": "f0_lobby", "provenance": "synthetic",
                      "temperature_c": 25 + i} for i in range(5)])
    rows = s.history("f0_lobby", since="2026-10-23T10:02:00")
    assert [r["temperature_c"] for r in rows] == [27, 28, 29]
    s.add_command("t", ROOM, "c1", "mqtt", {"x": 1})
    assert s.ack_command("c1", "applied") and not s.ack_command("c1", "applied")
    assert s.summary()["commands"] == {"applied": 1}


def test_validate_telemetry():
    good = {"schema": "sb.telemetry/1", "room_id": ROOM, "msg_id": "a1", "temperature": 27.2, "humidity": 60,
            "co2": 700, "lux": 120, "presence": True, "source": "mqtt_device_sim"}
    clean, probs = validate_telemetry(ROOM, good, {ROOM})
    assert clean["temperature"] == 27.2 and clean["presence"] is True and probs == []
    clean, probs = validate_telemetry(ROOM, dict(good, temperature=999, humidity="wet"), {ROOM})
    assert "temperature" not in clean and "humidity" not in clean and len(probs) == 2
    assert validate_telemetry(ROOM, dict(good, room_id="f0_lobby"), {ROOM})[0] is None   # topic mismatch
    assert validate_telemetry("f9", dict(good, room_id="f9"), {ROOM})[0] is None          # unknown room
    assert validate_telemetry(ROOM, {k: v for k, v in good.items() if k != "msg_id"}, {ROOM})[0] is None
    assert validate_telemetry(ROOM, [1, 2], {ROOM})[0] is None
    assert validate_telemetry(ROOM, dict(good, schema="other/9"), {ROOM})[0] is None


def test_validate_mq135_and_ina219_telemetry():
    payload = {
        "schema": "sb.telemetry/1", "room_id": ROOM, "msg_id": "sensor-1",
        "device_id": "room101-esp32", "mq135_raw": 2101, "mq135_adc_mv": 1718,
        "mq135_do_high": False, "ina219_shunt_voltage_mV": 18.0,
        "wifi_rssi_dbm": -50, "uptime_s": 1234, "actuator_rgb": "OFF",
        "fan_on": False, "relay_on": False,
    }

    clean, problems = validate_telemetry(ROOM, payload, {ROOM})

    assert clean["mq135_raw"] == 2101 and clean["mq135_adc_mv"] == 1718
    assert clean["ina219_shunt_voltage_mV"] == 18.0 and clean["wifi_rssi_dbm"] == -50
    assert clean["mq135_do_high"] is False and clean["relay_on"] is False
    assert clean["device_id"] == "room101-esp32" and clean["actuator_rgb"] == "OFF"
    assert problems == []

    clean, problems = validate_telemetry(
        ROOM, dict(payload, mq135_raw=5000, mq135_do_high="high", wifi_rssi_dbm=1), {ROOM}
    )
    assert "mq135_raw" not in clean and "mq135_do_high" not in clean and "wifi_rssi_dbm" not in clean
    assert len(problems) == 3


def test_ina219_zero_offset_noise_is_clamped_not_reported():
    base = {"schema": "sb.telemetry/1", "room_id": ROOM, "msg_id": "ina-1"}
    clean, problems = validate_telemetry(ROOM, dict(base, measured_current_mA=-0.2, measured_power_mW=-1.0,
                                                    measured_voltage_v=-0.01), {ROOM})
    assert clean["measured_current_mA"] == 0.0 and clean["measured_power_mW"] == 0.0
    assert clean["measured_voltage_v"] == 0.0 and problems == []
    clean, problems = validate_telemetry(ROOM, dict(base, measured_current_mA=-50.0), {ROOM})
    assert "measured_current_mA" not in clean and len(problems) == 1


def _device(host, port, on_cmd):
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="test-device")
    c.on_message = lambda cl, u, m: on_cmd(cl, json.loads(m.payload))
    c.connect(host, port)
    c.subscribe(topic(ROOM, "command"), qos=1)
    c.loop_start()
    time.sleep(0.3)
    return c


def test_bridge_end_to_end_with_broker(mqtt_broker, tmp_path, monkeypatch, caplog):
    host, port = mqtt_broker
    monkeypatch.setenv("MQTT_USERNAME", "")
    monkeypatch.setenv("MQTT_PASSWORD", "s3cret-should-not-appear")
    store = Store(str(tmp_path / "e.sqlite3"))
    ingested = []

    def ingest(p):
        ingested.append(p)
        return {"hvac_action": "NORMAL", "light_action": "ON", "fan_speed": 255, "light_level": 255,
                "servo_angle": 0, "occupancy_probability": 0.9}

    caplog.set_level(logging.DEBUG)
    bridge = MqttBridge(ingest, [ROOM], store=store, host=host, port=port, client_id="edge-test")
    bridge.start()
    assert wait_for(lambda: bridge.connected)
    cmds = []

    def on_cmd(cl, cmd):
        cmds.append(cmd)
        cl.publish(topic(ROOM, "ack"), json.dumps({"schema": "sb.ack/1", "msg_id": cmd["msg_id"], "status": "applied",
                                                   "applied": {"fan": cmd["fan_speed"]}}), qos=1)

    dev = _device(host, port, on_cmd)
    msg = {"schema": "sb.telemetry/1", "room_id": ROOM, "msg_id": "t-1", "temperature": 27.0, "humidity": 60.0,
           "source": "mqtt_device_sim"}
    dev.publish(topic(ROOM, "telemetry"), json.dumps(msg), qos=1)
    dev.publish(topic(ROOM, "telemetry"), json.dumps(msg), qos=1)                 # duplicate
    dev.publish(topic(ROOM, "telemetry"), "not json", qos=1)                      # invalid
    dev.publish(topic(ROOM, "telemetry"), json.dumps(dict(msg, msg_id="t-2", temperature=999.0)), qos=1)
    assert wait_for(lambda: bridge.stats["acks"] >= 2 and bridge.stats["rejected"] >= 1)
    st = bridge.status()
    assert st["stats"]["accepted"] == 2 and st["stats"]["duplicates"] == 1 and st["stats"]["field_problems"] == 1
    assert ingested[0]["transport"] == "mqtt" and "temperature" not in ingested[1]
    assert cmds[0]["in_reply_to"] == "t-1" and cmds[0]["schema"] == "sb.command/1"
    assert store.summary()["commands"].get("applied") == 2
    assert "s3cret-should-not-appear" not in caplog.text and "s3cret" not in json.dumps(st)
    dev.loop_stop(); dev.disconnect()
    bridge.stop()


def test_bridge_marks_unacknowledged_commands(mqtt_broker, tmp_path, monkeypatch):
    import edge.mqtt.mqtt_bridge as mb
    monkeypatch.setattr(mb, "ACK_TIMEOUT_S", 1.0)
    host, port = mqtt_broker
    store = Store(str(tmp_path / "e.sqlite3"))
    events = []
    bridge = MqttBridge(lambda p: {"hvac_action": "ECO", "light_action": "OFF", "fan_speed": 0, "light_level": 0,
                                   "servo_angle": 0, "occupancy_probability": 0.1},
                        [ROOM], store=store, host=host, port=port, client_id="edge-test-2",
                        on_event=lambda k, t, r: events.append(t))
    bridge.start()
    assert wait_for(lambda: bridge.connected)
    dev = _device(host, port, lambda cl, cmd: None)                              # never acknowledges
    dev.publish(topic(ROOM, "telemetry"), json.dumps({"room_id": ROOM, "msg_id": "x-1", "temperature": 26.0}), qos=1)
    assert wait_for(lambda: bridge.stats["ack_timeouts"] == 1, timeout=8)
    assert store.summary()["commands"] == {"timeout": 1}
    assert any("no acknowledgement" in e for e in events)
    dev.loop_stop(); dev.disconnect()
    bridge.stop()


def test_export_keeps_provenance_classes_apart(tmp_path):
    import subprocess, sys, csv
    db = str(tmp_path / "e.sqlite3")
    s = Store(db)
    s.add_reading("2026-10-23T10:00:00", ROOM, "room101_measured", {"temperature_c": 27.0}, msg_id="a")
    s.add_reading("2026-10-23T10:00:03", ROOM, "synthetic", {"temperature_c": 26.0}, msg_id="b")
    s.close()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = str(tmp_path / "x.csv")
    r = subprocess.run([sys.executable, os.path.join(root, "scripts", "export_store.py"), "--db", db, "--table", "readings",
                        "--out", out], capture_output=True, text=True)
    assert r.returncode == 2                                   # mixed classes refused
    r = subprocess.run([sys.executable, os.path.join(root, "scripts", "export_store.py"), "--db", db, "--table", "readings",
                        "--provenance", "room101_measured", "--out", out], capture_output=True, text=True)
    assert r.returncode == 0
    rows = list(csv.DictReader(open(out)))
    assert len(rows) == 1 and rows[0]["provenance"] == "room101_measured"


def test_bridge_reconnects_after_broker_restart(tmp_path):
    """The broker goes away and comes back on the same port: the bridge reports the disconnect and
    reconnects by itself (paho back-off 1-30 s)."""
    import asyncio, threading
    amqtt_broker = pytest.importorskip("amqtt.broker")
    from tests.conftest import free_port
    port = free_port()
    cfg = {"listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{port}"}}, "sys_interval": 0,
           "auth": {"allow-anonymous": True, "plugins": ["auth_anonymous"]}, "topic-check": {"enabled": False}}

    def start_broker():
        loop = asyncio.new_event_loop()
        b = amqtt_broker.Broker(cfg, loop=loop)
        threading.Thread(target=lambda: (asyncio.set_event_loop(loop), loop.run_until_complete(b.start()),
                                         loop.run_forever()), daemon=True).start()
        return loop, b

    loop, b = start_broker()
    time.sleep(1.5)
    events = []
    bridge = MqttBridge(lambda p: {}, [ROOM], host="127.0.0.1", port=port, client_id="edge-reconnect",
                        on_event=lambda k, t, r: events.append(t))
    bridge.start()
    assert wait_for(lambda: bridge.connected)
    asyncio.run_coroutine_threadsafe(b.shutdown(), loop).result(timeout=10)
    assert wait_for(lambda: not bridge.connected, timeout=15)
    loop2, b2 = start_broker()
    assert wait_for(lambda: bridge.connected, timeout=40)
    assert bridge.status()["stats"]["reconnects"] >= 1
    assert any("disconnected" in e for e in events)
    bridge.stop()
    asyncio.run_coroutine_threadsafe(b2.shutdown(), loop2)


def test_bridge_uses_per_actuator_topics_for_split_firmware(mqtt_broker, tmp_path):
    """A board that reports "cmd_topics": "split" gets one message per actuator on command/<actuator>,
    each with only its own fields and its own msg_id and acknowledgement."""
    import paho.mqtt.client as mqtt
    host, port = mqtt_broker
    store = Store(str(tmp_path / "s.sqlite3"))
    bridge = MqttBridge(lambda p: {"hvac_action": "NORMAL", "light_action": "ON", "fan_speed": 255, "light_level": 128,
                                   "servo_angle": 0, "occupancy_probability": 0.8, "ac_led": "COOL", "status_led": "AI"},
                        [ROOM], store=store, host=host, port=port, client_id="edge-split")
    bridge.start()
    assert wait_for(lambda: bridge.connected)
    got = []
    dev = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="split-device")

    def on_msg(cl, u, m):
        cmd = json.loads(m.payload)
        got.append((m.topic, cmd))
        cl.publish(topic(ROOM, "ack"), json.dumps({"schema": "sb.ack/1", "msg_id": cmd["msg_id"], "status": "applied"}),
                   qos=1)

    dev.on_message = on_msg
    dev.connect(host, port)
    dev.subscribe([(topic(ROOM, "command"), 1), (topic(ROOM, "command/+"), 1)])
    dev.loop_start()
    dev.publish(topic(ROOM, "status"), json.dumps({"state": "online", "cmd_topics": "split"}), qos=1, retain=True)
    assert wait_for(lambda: bridge.split_for(ROOM))
    dev.publish(topic(ROOM, "telemetry"), json.dumps({"room_id": ROOM, "msg_id": "s-1", "temperature": 26.0}), qos=1)
    assert wait_for(lambda: bridge.stats["acks"] >= 4)
    by_topic = {t.rsplit("/", 1)[1]: c for t, c in got}
    assert set(by_topic) == {"fan", "light", "ac_led", "status_led"}
    assert {k for k in by_topic["fan"] if k in ("fan_speed", "light_level", "ac_led", "status_led")} == {"fan_speed"}
    assert by_topic["light"]["light_level"] == 128 and "fan_speed" not in by_topic["light"]
    assert by_topic["ac_led"] == {**by_topic["ac_led"], "ac_led": "COOL", "actuator": "ac_led"}
    assert len({c["msg_id"] for c in by_topic.values()}) == 4
    assert all(c["in_reply_to"] == "s-1" for c in by_topic.values())
    assert store.summary()["commands"].get("applied") == 4
    assert bridge.status()["room_cmd_topics"] == {ROOM: "split"}
    # the board restarts with old firmware (no cmd_topics): back to the combined topic
    dev.publish(topic(ROOM, "status"), json.dumps({"state": "online"}), qos=1, retain=True)
    assert wait_for(lambda: not bridge.split_for(ROOM))
    got.clear()
    dev.publish(topic(ROOM, "telemetry"), json.dumps({"room_id": ROOM, "msg_id": "s-2", "temperature": 26.0}), qos=1)
    assert wait_for(lambda: len(got) >= 1)
    time.sleep(0.3)
    assert [t for t, _ in got] == [topic(ROOM, "command")] and got[0][1]["fan_speed"] == 255
    dev.publish(topic(ROOM, "status"), b"", qos=1, retain=True)          # clear the retained status
    dev.loop_stop(); dev.disconnect()
    bridge.stop()


def test_command_topics_and_actuator_helpers():
    import edge.mqtt.mqtt_bridge as mb
    assert mb.command_topic(ROOM, "fan") == f"sb/v1/room/{ROOM}/command/fan"
    assert mb.command_topic(ROOM) == f"sb/v1/room/{ROOM}/command"
    with pytest.raises(ValueError):
        mb.command_topic(ROOM, "heater")
    assert mb.actuator_for({"fan": "ON", "hold_s": 30}) == "fan"
    assert mb.actuator_for({"rgb": "RED"}) == "light"
    with pytest.raises(ValueError):
        mb.actuator_for({"fan": "ON", "rgb": "RED"})
    with pytest.raises(ValueError):
        mb.actuator_for({"hold_s": 5})
    monkey = os.environ.get("MQTT_COMMAND_MODE")
    try:
        os.environ["MQTT_COMMAND_MODE"] = "sideways"
        with pytest.raises(ValueError):
            MqttBridge(lambda p: {}, [ROOM])
    finally:
        if monkey is None:
            os.environ.pop("MQTT_COMMAND_MODE", None)
        else:
            os.environ["MQTT_COMMAND_MODE"] = monkey


def test_ble_gateway_puts_the_topic_actuator_into_the_payload():
    import edge.services.ble_gateway as bg
    assert bg.command_actuator(bg.COMMAND_TOPIC) is None
    assert bg.command_actuator(bg.COMMAND_TOPIC + "/light") == "light"
    assert bg.command_actuator(bg.COMMAND_TOPIC + "/heater") is False
    assert bg.command_actuator(bg.ACK_TOPIC) is False
    gw = bg.BleGateway(host="127.0.0.1", port=1, redundant=True)
    written = []

    class FakeClient:
        is_connected = True

    class Msg:
        def __init__(self, t, p):
            self.topic, self.payload = t, p

    gw._mqtt_connected = gw._ble_connected = True
    gw._loop, gw._ble_client = object(), FakeClient()
    gw._negotiated_mtu = lambda c: 247
    gw._write_command = lambda client, seq, payload: written.append(json.loads(payload))
    import asyncio
    real = asyncio.run_coroutine_threadsafe
    asyncio.run_coroutine_threadsafe = lambda coro, loop: type("F", (), {"add_done_callback": lambda s, cb: None})()
    try:
        gw._on_mqtt_message(None, None, Msg(bg.COMMAND_TOPIC + "/fan",
                                            json.dumps({"schema": "sb.command/1", "msg_id": "m1", "fan": "ON"}).encode()))
        gw._on_mqtt_message(None, None, Msg(bg.COMMAND_TOPIC,
                                            json.dumps({"schema": "sb.command/1", "msg_id": "m2", "fan_speed": 0}).encode()))
        gw._on_mqtt_message(None, None, Msg(bg.COMMAND_TOPIC + "/heater",
                                            json.dumps({"schema": "sb.command/1", "msg_id": "m3"}).encode()))
    finally:
        asyncio.run_coroutine_threadsafe = real
    assert written == [{"schema": "sb.command/1", "msg_id": "m1", "fan": "ON", "actuator": "fan"},
                       {"schema": "sb.command/1", "msg_id": "m2", "fan_speed": 0}]
