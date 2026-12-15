#!/usr/bin/env python3
"""Refresh the numbers in brand.json from the job database, so the copy never drifts.

    uv run --project server python marketing/stats.py           # write brand.json
    uv run --project server python marketing/stats.py --dry-run # only print

Uses the server's settings (JOBGET_DATABASE_URL, see server/.env.example).
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from jobget.core.db import get_engine
from sqlalchemy import text

BRAND = Path(__file__).resolve().parent / "brand.json"

# Counted over open jobs only: closed postings are not something to promise.
QUERIES = {
    "jobs": "select count(*) from jobs where is_open",
    "companies": "select count(distinct company_id) from jobs where is_open",
    "interns": "select count(*) from jobs where is_open and job_type = 'intern'",
    # sources that currently yield at least one open job
    "sources": """select count(distinct js.source_id) from job_sources js
                  join jobs j on j.id = js.job_id where j.is_open""",
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    with get_engine().connect() as c:
        stats = {k: c.execute(text(q)).scalar_one() for k, q in QUERIES.items()}
    stats["as_of"] = date.today().isoformat()

    brand = json.loads(BRAND.read_text("utf-8"))
    old = {k: brand["stats"].get(k) for k in stats}
    for k, v in stats.items():
        print(f"{k}: {old[k]} -> {v}")
    if not args.dry_run:
        brand["stats"].update(stats)
        BRAND.write_text(json.dumps(brand, ensure_ascii=False, indent=2) + "\n", "utf-8")
        print("brand.json updated; run render.py to redraw")


if __name__ == "__main__":
    main()
