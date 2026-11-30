#!/usr/bin/env python3
"""Copy the edge brain's SQLite store into PostgreSQL (same schema, same ids, provenance kept).

    python scripts/migrate_store_to_postgres.py --sqlite output/edge_store.sqlite3 \\
        --postgres postgresql://edge@127.0.0.1:5432/edge          # password: PGPASSWORD or ~/.pgpass

Safe to run again: rows whose id is already in PostgreSQL are skipped, and the id sequences are moved past
the copied rows so new rows never collide. The SQLite file is opened read-only and never changed. At the
end every table's row count and the provenance counts are compared; any difference exits with status 1.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from edge.services.store import Store, is_postgres, redact  # noqa: E402

TABLES = ("readings", "decisions", "events", "predictions", "commands", "room_snapshots")


def copy(sqlite_path: str, pg_url: str, batch: int = 5000, log=print) -> dict:
    if not is_postgres(pg_url):
        raise ValueError("--postgres must be a postgresql:// URL")
    src = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    src_version = src.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
    dst = Store(pg_url)                        # creates / migrates the schema
    if dst.schema_version() < (src_version or 0):
        raise RuntimeError(f"PostgreSQL schema v{dst.schema_version()} is older than the SQLite store v{src_version}")
    report = {}
    for t in TABLES:
        cols = [r[1] for r in src.execute(f"PRAGMA table_info({t})")]
        n_src = src.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        sql = (f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
               f"ON CONFLICT (id) DO NOTHING")
        copied, last = 0, 0
        while True:
            rows = src.execute(f"SELECT {', '.join(cols)} FROM {t} WHERE id > ? ORDER BY id LIMIT ?",
                               (last, batch)).fetchall()
            if not rows:
                break
            with dst.lock, dst.db.transaction():
                cur = dst.db.cursor()
                cur.executemany(sql, [tuple(r) for r in rows])
            copied += len(rows)
            last = rows[-1]["id"]
        with dst.lock:
            dst.db.execute(f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
                           f"GREATEST((SELECT COALESCE(MAX(id), 0) FROM {t}), 1))")
            n_dst = dst.db.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"]
        report[t] = {"sqlite": n_src, "postgresql": n_dst}
        log(f"{t:15s} sqlite {n_src:8d}  postgresql {n_dst:8d}")
    prov_src = {k: dict(src.execute(f"SELECT provenance, COUNT(*) FROM {k} GROUP BY provenance").fetchall())
                for k in ("readings", "room_snapshots")}
    summary = dst.summary()
    prov_dst = {k: summary["provenance"][k] for k in ("readings", "room_snapshots")}
    report["provenance"] = {"sqlite": prov_src, "postgresql": prov_dst}
    src.close()
    dst.close()
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sqlite", required=True)
    ap.add_argument("--postgres", default=os.environ.get("EDGE_DB", ""))
    ap.add_argument("--batch", type=int, default=5000)
    a = ap.parse_args(argv)
    if not os.path.exists(a.sqlite):
        ap.error(f"{a.sqlite} not found")
    print(f"copying {a.sqlite} -> {redact(a.postgres)}")
    r = copy(a.sqlite, a.postgres, a.batch)
    bad = [t for t in TABLES if r[t]["postgresql"] < r[t]["sqlite"]]
    if r["provenance"]["sqlite"] != r["provenance"]["postgresql"]:
        bad.append("provenance")
    print("OK: every row is in PostgreSQL" if not bad else f"MISMATCH in {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
