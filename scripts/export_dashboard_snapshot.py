"""Export the marts the dashboard reads to Parquet in dashboard/snapshot/.

The hosted dashboard (Streamlit Community Cloud) has no dbt build, so it reads this snapshot.
Data is SYNTHETIC and seeded, so the snapshot only changes when the models or generator do.

    python scripts/export_dashboard_snapshot.py          # write the snapshot
    python scripts/export_dashboard_snapshot.py --check  # fail if it differs from the build
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))
import queries as q  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    con = duckdb.connect(str(q.DEFAULT_DB), read_only=True)
    q.SNAPSHOT_DIR.mkdir(exist_ok=True)
    stale = []
    for t in q.SNAPSHOT_TABLES:
        path = (q.SNAPSHOT_DIR / f"{t}.parquet").as_posix()
        if args.check:
            if not Path(path).exists():
                stale.append(f"{t}: missing")
                continue
            diff = con.execute(
                f"""
                select (select count(*) from (select * from marts.{t} except all
                                              select * from read_parquet('{path}')))
                     + (select count(*) from (select * from read_parquet('{path}') except all
                                              select * from marts.{t}))
                """
            ).fetchone()[0]
            if diff:
                stale.append(f"{t}: {diff} rows differ")
        else:
            con.execute(
                f"copy (select * from marts.{t} order by all) to '{path}' "
                "(format parquet, compression zstd)"
            )
            n = con.execute(f"select count(*) from read_parquet('{path}')").fetchone()[0]
            print(f"{t:40s} {n:>7,} rows")
    if stale:
        print("Dashboard snapshot is out of date; run python scripts/export_dashboard_snapshot.py")
        print("\n".join(stale))
        return 1
    if args.check:
        print(f"Dashboard snapshot matches the build ({len(q.SNAPSHOT_TABLES)} tables).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
