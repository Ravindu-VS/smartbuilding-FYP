"""The edge store on PostgreSQL behaves like the SQLite store, and an existing SQLite store moves across intact.

Needs a database: TEST_DATABASE_URL=postgresql://user:pw@127.0.0.1:5432/db python -m pytest tests/test_store_postgres.py
Every test runs in its own schema, dropped afterwards."""
import os
import subprocess
import sys
import uuid

import pytest

from edge.services.store import Store, redact

DSN = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOM = "f2_office_a"


@pytest.fixture()
def pg_url():
    import psycopg
    schema = "t_" + uuid.uuid4().hex[:10]
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute(f"CREATE SCHEMA {schema}")
    sep = "&" if "?" in DSN else "?"
    yield f"{DSN}{sep}options=-csearch_path%3D{schema}"
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute(f"DROP SCHEMA {schema} CASCADE")


def fill(s: Store):
    assert s.add_reading("2026-11-29T10:00:00", ROOM, "room101_measured", {"temperature_c": 27.1, "presence": True},
                         msg_id="m-1", source="mqtt")
    assert not s.add_reading("2026-11-29T10:00:00", ROOM, "room101_measured", {"temperature_c": 27.1}, msg_id="m-1")
    s.add_reading("2026-11-29T10:00:03", "f2_office_b", "synthetic", {"temperature_c": 25.0}, msg_id=None)
    s.add_decision("2026-11-29T10:00:00", ROOM, "room101_measured", controller="ai", mode="ECO", p_occupied=0.8,
                   proposed={"fan": 1}, applied={"fan": 1}, safety_notes=["R1"], verified=True)
    s.add_event("system", "hello", ROOM, {"a": 1})
    s.add_predictions([("2026-11-29T10:00:00", ROOM, "occupancy", "v4", "production", 0.8, 1.0),
                       ("2026-11-29T10:00:00", ROOM, "occupancy", "v5", "shadow", 0.7, 1.0)])
    s.add_snapshots([{"ts": "2026-11-29T10:00:00", "room_id": ROOM, "provenance": "room101_measured",
                      "temperature_c": 27.0, "energy_wh": 12.345678901}])
    s.add_command("2026-11-29T10:00:00", ROOM, "c-1", "mqtt", {"fan_speed": 255})
    s.add_command("2026-11-29T10:00:00", ROOM, "c-1", "mqtt", {"fan_speed": 255})      # duplicate ignored
    assert s.ack_command("c-1", "applied") and not s.ack_command("c-1", "applied")


def test_postgres_store_matches_sqlite_behaviour(pg_url, tmp_path):
    results = {}
    for name, target in (("sqlite", str(tmp_path / "e.sqlite3")), ("pg", pg_url)):
        s = Store(target)
        assert s.applied == [1, 2] and Store(target).applied == []       # migrations run once
        fill(s)
        summ = s.summary()
        hist = s.history(ROOM, table="readings")
        results[name] = (summ["tables"], summ["provenance"], summ["commands"],
                         [(h["msg_id"], h["temperature_c"], h["presence"]) for h in hist],
                         s.history(ROOM)[0]["energy_wh"], [e["text"] for e in s.events(kind="system")])
        s.close()
    assert results["pg"] == results["sqlite"]
    assert results["pg"][4] == pytest.approx(12.345678901, abs=1e-9)     # double precision, not float4


def test_summary_never_shows_the_password(pg_url):
    s = Store(pg_url)
    summ = s.summary()
    assert summ["backend"] == "postgresql" and ":" not in summ["path"].split("@")[0].split("//")[1]
    assert redact("postgresql://edge:secret@db:5432/edge") == "postgresql://edge@db:5432/edge"
    s.close()


def test_postgres_store_reconnects_after_the_server_drops_it(pg_url):
    import psycopg
    s = Store(pg_url)
    pid = s.db.info.backend_pid
    with psycopg.connect(DSN, autocommit=True) as admin:
        admin.execute("SELECT pg_terminate_backend(%s)", (pid,))
    s.add_event("system", "after the drop")                          # reconnects once and writes
    assert s.db.info.backend_pid != pid
    assert s.events(kind="system")[0]["text"] == "after the drop"
    s.close()


def test_sqlite_store_moves_to_postgres_intact_and_twice_is_harmless(pg_url, tmp_path):
    db = str(tmp_path / "old.sqlite3")
    s = Store(db)
    fill(s)
    s.close()
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "migrate_store_to_postgres.py"), "--sqlite", db,
           "--postgres", pg_url]
    for _ in range(2):
        r = subprocess.run(cmd, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "OK: every row is in PostgreSQL" in r.stdout
    pg = Store(pg_url)
    old = Store(db)
    assert pg.summary()["tables"] == old.summary()["tables"]
    assert pg.history(ROOM, table="readings") == old.history(ROOM, table="readings")
    pg.add_event("system", "new row after the copy")                 # sequences moved past the copied ids
    assert pg.events(limit=1)[0]["id"] > old.events(limit=1)[0]["id"]
    pg.close()
    old.close()
