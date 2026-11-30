"""
Persistent store for the edge brain: PostgreSQL or SQLite, same schema and migrations.

    Store("postgresql://edge@127.0.0.1:5432/edge")   # the Pi (EDGE_DB); password from PGPASSWORD or the URL
    Store("output/edge_store.sqlite3")                # a file: development, tests, offline fallback

Every row carries its provenance (data_source classes in data/manifest.json):
  room101_measured   readings from the real room's board (HTTP or MQTT)
  synthetic          simulated rooms (the twin)
  prediction         model outputs (occupancy probabilities, temperature forecasts, shadow models)
  derived            values computed from others
A model prediction is never written as a measurement.

Migrations are applied in order at start-up and recorded in schema_migrations; applying them
again is a no-op, so restarting the service never duplicates tables or rows, and historical
data is never dropped.  SQLite runs in WAL mode so the API reads while the control loop writes;
PostgreSQL holds an advisory lock while it migrates and reconnects once after a lost connection.
Duplicate board messages (same room and msg_id) are ignored by a unique index on both.
scripts/migrate_store_to_postgres.py copies an existing SQLite store into PostgreSQL.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
from urllib.parse import urlsplit, urlunsplit
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence

PROVENANCE = ("room101_measured", "synthetic", "prediction", "derived", "public_real")

MIGRATIONS: List[tuple] = [
    (1, "readings, decisions, events, predictions, commands", """
        CREATE TABLE readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, room_id TEXT NOT NULL, room_number INTEGER,
            provenance TEXT NOT NULL CHECK (provenance IN ('room101_measured','synthetic','derived')),
            source TEXT, msg_id TEXT,
            temperature_c REAL, humidity_pct REAL, lux REAL, co2_ppm REAL, co2_source TEXT,
            presence INTEGER, pir INTEGER, power_w REAL,
            flags TEXT, received_utc TEXT NOT NULL);
        CREATE UNIQUE INDEX readings_msg ON readings(room_id, msg_id) WHERE msg_id IS NOT NULL;
        CREATE INDEX readings_room_ts ON readings(room_id, ts);
        CREATE TABLE decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, room_id TEXT NOT NULL, provenance TEXT NOT NULL,
            controller TEXT, model_version TEXT, mode TEXT, p_occupied REAL,
            proposed TEXT, applied TEXT, safety_notes TEXT, failsafe TEXT, verified INTEGER);
        CREATE INDEX decisions_room_ts ON decisions(room_id, ts);
        CREATE TABLE events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, kind TEXT NOT NULL, room_id TEXT, text TEXT, data TEXT);
        CREATE INDEX events_ts ON events(ts);
        CREATE TABLE predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, room_id TEXT, task TEXT NOT NULL, model_version TEXT, role TEXT,
            value REAL, truth REAL, provenance TEXT NOT NULL DEFAULT 'prediction' CHECK (provenance = 'prediction'));
        CREATE INDEX predictions_task_ts ON predictions(task, ts);
        CREATE TABLE commands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, room_id TEXT NOT NULL, msg_id TEXT NOT NULL UNIQUE, transport TEXT,
            payload TEXT, status TEXT NOT NULL, ack_ts TEXT, detail TEXT);
    """),
    (2, "room_snapshots: periodic state of every room (simulated and real) for history", """
        CREATE TABLE room_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, room_id TEXT NOT NULL, room_number INTEGER, provenance TEXT NOT NULL,
            mode TEXT, temperature_c REAL, humidity_pct REAL, co2_ppm REAL, lux REAL, occupants INTEGER,
            p_occupied REAL, power_w REAL, energy_wh REAL, hvac TEXT, setpoint_c REAL, light TEXT);
        CREATE INDEX room_snapshots_room_ts ON room_snapshots(room_id, ts);
    """),
]


def pg_sql(sql: str) -> str:
    """The SQLite migration text in PostgreSQL syntax (64-bit ids, double precision)."""
    sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
    return re.sub(r"\bREAL\b", "DOUBLE PRECISION", sql)


def is_postgres(target: str) -> bool:
    return target.startswith(("postgresql://", "postgres://"))


def redact(target: str) -> str:
    """A store location that is safe to show: no password."""
    if not is_postgres(target):
        return target
    u = urlsplit(target)
    host = u.hostname or ""
    netloc = (f"{u.username}@" if u.username else "") + host + (f":{u.port}" if u.port else "")
    return urlunsplit((u.scheme, netloc, u.path, "", ""))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Store:
    MIGRATION_LOCK = 0x5B5701   # pg advisory lock id

    def __init__(self, path: str):
        self.path = path
        self.backend = "postgresql" if is_postgres(path) else "sqlite"
        self.lock = threading.Lock()
        if self.backend == "postgresql":
            self._pg_connect()
        else:
            if path != ":memory:":
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            self.db = sqlite3.connect(path, check_same_thread=False, timeout=10.0)
            self.db.row_factory = sqlite3.Row
            if path != ":memory:":
                self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA foreign_keys=ON")
        self.applied = self.migrate()

    # ------------------------------------------------------------------ backend
    def _pg_connect(self) -> None:
        import psycopg
        from psycopg.rows import dict_row
        self.db = psycopg.connect(self.path, autocommit=True, row_factory=dict_row, connect_timeout=10,
                                  application_name="edge-brain-store")

    def _x(self, sql: str, args: Sequence = (), many: bool = False):
        """Run one statement (caller holds self.lock); returns the cursor.  SQL is written for SQLite:
        '?' placeholders and INSERT OR IGNORE are translated for PostgreSQL."""
        if self.backend == "sqlite":
            return self.db.executemany(sql, args) if many else self.db.execute(sql, args)
        q = sql.replace("?", "%s")
        if q.startswith("INSERT OR IGNORE"):
            q = q.replace("INSERT OR IGNORE", "INSERT", 1) + " ON CONFLICT DO NOTHING"
        import psycopg
        for attempt in (1, 2):
            try:
                if many:
                    cur = self.db.cursor()
                    with self.db.transaction():
                        cur.executemany(q, list(args))
                    return cur
                return self.db.execute(q, args)
            except psycopg.OperationalError:
                if attempt == 2 or not self.db.closed and not self.db.broken:
                    raise
                self._pg_connect()            # the server restarted: one fresh connection, then retry

    def _commit(self) -> None:
        if self.backend == "sqlite":
            self.db.commit()

    # ------------------------------------------------------------------ schema
    def migrate(self) -> List[int]:
        with self.lock:
            if self.backend == "postgresql":
                return self._migrate_pg()
            self.db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, "
                            "applied_utc TEXT NOT NULL, description TEXT)")
            done = {r[0] for r in self.db.execute("SELECT version FROM schema_migrations")}
            applied = []
            for version, desc, sql in MIGRATIONS:
                if version in done:
                    continue
                with self.db:                                  # one transaction per migration
                    self.db.executescript("BEGIN;" + sql + ";")  # executescript commits; wrapped for clarity
                    self.db.execute("INSERT INTO schema_migrations VALUES (?,?,?)", (version, utc_now(), desc))
                applied.append(version)
            self.db.commit()
            return applied

    def _migrate_pg(self) -> List[int]:
        applied = []
        self.db.execute("SELECT pg_advisory_lock(%s)", (self.MIGRATION_LOCK,))
        try:
            self.db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, "
                            "applied_utc TEXT NOT NULL, description TEXT)")
            done = {r["version"] for r in self.db.execute("SELECT version FROM schema_migrations")}
            for version, desc, sql in MIGRATIONS:
                if version in done:
                    continue
                with self.db.transaction():                     # one transaction per migration
                    self.db.execute(pg_sql(sql))
                    self.db.execute("INSERT INTO schema_migrations VALUES (%s,%s,%s)", (version, utc_now(), desc))
                applied.append(version)
        finally:
            self.db.execute("SELECT pg_advisory_unlock(%s)", (self.MIGRATION_LOCK,))
        return applied

    def schema_version(self) -> int:
        r = self._x("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
        return int((r["v"] if self.backend == "postgresql" else r[0]) or 0)

    # ------------------------------------------------------------------ writes
    def add_reading(self, ts: str, room_id: str, provenance: str, values: Dict[str, Any], *, room_number=None,
                    source: Optional[str] = None, msg_id: Optional[str] = None, flags: Optional[Dict] = None) -> bool:
        """Insert one reading; returns False when (room, msg_id) was already stored (duplicate)."""
        if provenance not in ("room101_measured", "synthetic", "derived"):
            raise ValueError(f"a reading cannot have provenance {provenance!r}")
        with self.lock:
            cur = self._x(
                "INSERT OR IGNORE INTO readings (ts, room_id, room_number, provenance, source, msg_id, temperature_c, "
                "humidity_pct, lux, co2_ppm, co2_source, presence, pir, power_w, flags, received_utc) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (ts, room_id, room_number, provenance, source, msg_id, values.get("temperature_c"),
                 values.get("humidity_pct"), values.get("lux"), values.get("co2_ppm"), values.get("co2_source"),
                 _int(values.get("presence")), _int(values.get("pir")), values.get("power_w"),
                 json.dumps(flags) if flags else None, utc_now()))
            self._commit()
            return cur.rowcount == 1

    def add_decision(self, ts: str, room_id: str, provenance: str, *, controller: str, mode: str,
                     p_occupied: Optional[float], proposed: Dict, applied: Dict, safety_notes: Sequence[str] = (),
                     failsafe: Optional[str] = None, model_version: Optional[str] = None,
                     verified: Optional[bool] = None) -> None:
        with self.lock:
            self._x(
                "INSERT INTO decisions (ts, room_id, provenance, controller, model_version, mode, p_occupied, proposed, "
                "applied, safety_notes, failsafe, verified) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (ts, room_id, provenance, controller, model_version, mode, p_occupied, json.dumps(proposed),
                 json.dumps(applied), json.dumps(list(safety_notes)), failsafe, _int(verified)))
            self._commit()

    def add_event(self, kind: str, text: str, room_id: Optional[str] = None, data: Optional[Dict] = None,
                  ts: Optional[str] = None) -> None:
        with self.lock:
            self._x("INSERT INTO events (ts, kind, room_id, text, data) VALUES (?,?,?,?,?)",
                    (ts or utc_now(), kind, room_id, text, json.dumps(data, default=str) if data else None))
            self._commit()

    def add_predictions(self, rows: Iterable[tuple]) -> None:
        """rows: (ts, room_id, task, model_version, role, value, truth)"""
        with self.lock:
            rows = list(rows)
            if rows:
                self._x("INSERT INTO predictions (ts, room_id, task, model_version, role, value, truth) "
                        "VALUES (?,?,?,?,?,?,?)", rows, many=True)
            self._commit()

    def add_snapshots(self, rows: Iterable[Dict]) -> None:
        cols = ("ts", "room_id", "room_number", "provenance", "mode", "temperature_c", "humidity_pct", "co2_ppm",
                "lux", "occupants", "p_occupied", "power_w", "energy_wh", "hvac", "setpoint_c", "light")
        with self.lock:
            data = [tuple(r.get(c) for c in cols) for r in rows]
            if data:
                self._x(f"INSERT INTO room_snapshots ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                        data, many=True)
            self._commit()

    def add_command(self, ts: str, room_id: str, msg_id: str, transport: str, payload: Dict) -> None:
        with self.lock:
            self._x("INSERT OR IGNORE INTO commands (ts, room_id, msg_id, transport, payload, status) "
                    "VALUES (?,?,?,?,?, 'sent')", (ts, room_id, msg_id, transport, json.dumps(payload)))
            self._commit()

    def ack_command(self, msg_id: str, status: str, detail: Optional[str] = None) -> bool:
        with self.lock:
            cur = self._x("UPDATE commands SET status=?, ack_ts=?, detail=? WHERE msg_id=? AND status='sent'",
                          (status, utc_now(), detail, msg_id))
            self._commit()
            return cur.rowcount == 1

    # ------------------------------------------------------------------ reads
    def history(self, room_id: str, since: Optional[str] = None, until: Optional[str] = None, limit: int = 1000,
                table: str = "room_snapshots") -> List[Dict]:
        if table not in ("room_snapshots", "readings", "decisions", "predictions"):
            raise ValueError("unknown table")
        q, args = f"SELECT * FROM {table} WHERE room_id = ?", [room_id]
        if since:
            q += " AND ts >= ?"
            args.append(since)
        if until:
            q += " AND ts <= ?"
            args.append(until)
        q += " ORDER BY ts DESC, id DESC LIMIT ?"
        args.append(int(min(max(limit, 1), 20000)))
        with self.lock:
            rows = [dict(r) for r in self._x(q, args).fetchall()]
        return rows[::-1]

    def events(self, limit: int = 100, kind: Optional[str] = None) -> List[Dict]:
        q, args = "SELECT * FROM events", []
        if kind:
            q += " WHERE kind = ?"
            args.append(kind)
        q += " ORDER BY id DESC LIMIT ?"
        args.append(int(min(max(limit, 1), 5000)))
        with self.lock:
            return [dict(r) for r in self._x(q, args).fetchall()]

    def summary(self) -> Dict:
        def pairs(q):
            return {tuple(r.values())[0] if isinstance(r, dict) else r[0]:
                    tuple(r.values())[1] if isinstance(r, dict) else r[1] for r in self._x(q).fetchall()}

        with self.lock:
            out = {"path": redact(self.path), "backend": self.backend, "tables": {}}
            r = self._x("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
            out["schema_version"] = int((r["v"] if isinstance(r, dict) else r[0]) or 0)
            for t in ("readings", "decisions", "events", "predictions", "commands", "room_snapshots"):
                c = self._x(f"SELECT COUNT(*) AS n FROM {t}").fetchone()
                out["tables"][t] = int(c["n"] if isinstance(c, dict) else c[0])
            out["provenance"] = {
                "readings": pairs("SELECT provenance, COUNT(*) FROM readings GROUP BY provenance"),
                "room_snapshots": pairs("SELECT provenance, COUNT(*) FROM room_snapshots GROUP BY provenance"),
                "predictions": pairs("SELECT role, COUNT(*) FROM predictions GROUP BY role"),
            }
            out["commands"] = pairs("SELECT status, COUNT(*) FROM commands GROUP BY status")
        return out

    def close(self) -> None:
        with self.lock:
            self.db.close()


def _int(v) -> Optional[int]:
    if v is None:
        return None
    return int(bool(v))
