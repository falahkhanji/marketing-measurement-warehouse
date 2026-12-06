"""Compile the dbt analyses and run each one against the local DuckDB warehouse.

    dbt build                                   # the marts must exist first
    python scripts/run_analyses.py              # prints every result
    python scripts/run_analyses.py --markdown docs/analysis_results.md

Exits non-zero if any analysis fails to compile, fails to run or returns no rows, so CI can
use it as a check. All data is SYNTHETIC: results are properties of the simulation.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
COMPILED = ROOT / "target" / "compiled" / "wadi_weft" / "analyses"


def fmt(value) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return f"{value:,f}"  # keeps the scale the query rounded to
    if isinstance(value, float):
        return f"{value:,.4g}" if abs(value) < 1000 else f"{value:,.0f}"
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)


def question(sql_path: Path) -> str:
    # the first comment line of the source file, without the "-- Qn." prefix
    first = sql_path.read_text().splitlines()[0].removeprefix("--").strip()
    return first.split(" ", 1)[1] if first[:1] == "Q" else first


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--markdown", help="also write the results to this Markdown file")
    args = ap.parse_args()

    dbt = Path(sys.executable).with_name("dbt")
    subprocess.run([str(dbt), "compile", "--quiet", "--select", "resource_type:analysis"], cwd=ROOT, check=True)

    duck_dir = os.environ.get("WW_DUCKDB_DIR", "warehouse")
    con = duckdb.connect(str(ROOT / duck_dir / "analytics.duckdb"), read_only=True)
    os.chdir(ROOT)  # analyses that read data/_truth use paths relative to the project

    sources = sorted((ROOT / "analyses").glob("*.sql"))
    out = ["# Analysis results", "",
           "Output of `python scripts/run_analyses.py --markdown docs/analysis_results.md` on the DuckDB build.",
           "The data is SYNTHETIC, so every number here is a property of the simulation, not a business finding.",
           "The SQL is in `analyses/`; each file's header says how to read its result.", ""]
    failed = []
    for src in sources:
        compiled = COMPILED / src.name
        try:
            cur = con.execute(compiled.read_text())
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            if not rows:
                raise RuntimeError("returned no rows")
        except Exception as exc:  # report every failure, then exit non-zero
            failed.append(src.name)
            print(f"FAIL {src.name}: {exc}")
            continue
        print(f"\n== {src.name} ({len(rows)} rows)")
        print(" | ".join(cols))
        for r in rows[:20]:
            print(" | ".join(fmt(v) for v in r))
        out += [f"## {src.stem.replace('_', ' ', 1)}", "", question(src), "",
                "| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
        out += ["| " + " | ".join(fmt(v).replace("|", "\\|") for v in r) + " |" for r in rows]
        out.append("")

    if args.markdown:
        Path(args.markdown).write_text("\n".join(out))
    if failed:
        raise SystemExit(f"{len(failed)} analyses failed: {', '.join(failed)}")
    print(f"\nAll {len(sources)} analyses ran.")


if __name__ == "__main__":
    main()
