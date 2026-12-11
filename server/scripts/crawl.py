"""Crawl sources into the database (the production pipeline, without Celery).

uv run python scripts/crawl.py --import ../data/eval/seeds.txt   # add seeds as sources
uv run python scripts/crawl.py --import seeds.txt --recipes ../data/recipes  # + learned recipes
uv run python scripts/crawl.py --due                              # crawl what is due
uv run python scripts/crawl.py --only 163 --cap 50                # one source, now
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy import func, select

from jobget.core.db import get_sessionmaker
from jobget.core.llm import get_llm
from jobget.crawl.harness import parse_seeds
from jobget.crawl.recipe import FileRecipes
from jobget.domain.models import Job, JobSource, Source
from jobget.pipeline.runner import crawl_batch, due_sources, import_seeds


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--import", dest="seeds", help="file of seed URLs to add as sources")
    ap.add_argument("--recipes", help="with --import: directory of learned recipes to reuse")
    ap.add_argument("--due", action="store_true", help="crawl every source that is due")
    ap.add_argument("--only", help="crawl sources whose URL contains this, now")
    ap.add_argument("--cap", type=int, help="most job pages per source")
    ap.add_argument("--provider")
    ap.add_argument("--notes", action="store_true", help="print each source's notes")
    args = ap.parse_args()

    with get_sessionmaker()() as db:
        if args.seeds:
            store = FileRecipes(Path(args.recipes)) if args.recipes else None
            added = import_seeds(db, parse_seeds(Path(args.seeds).read_text()), recipes=store)
            print(f"sources: {len(added)} from {args.seeds}")
        if args.only:
            sources = [s for s in db.scalars(select(Source)) if args.only in s.url]
        elif args.due:
            sources = due_sources(db)
        else:
            return 0
        print(f"crawling {len(sources)} source(s)", flush=True)
        reports = crawl_batch(db, sources, get_llm(args.provider), args.cap)
        for src, r in zip(sources, reports, strict=True):
            print(
                f"  {r.status:<11} listed {r.listed:>4}  new {r.new_jobs:>3}  updated "
                f"{r.updated:>3}  unchanged {r.unchanged:>3}  rejected {r.rejected:>3}  "
                f"closed {r.closed:>2}  tok nav {r.nav_tokens:>6} extract {r.extract_tokens:>6}"
                f"  {r.seconds:>5.0f}s  {src.url[:50]}  -> source {src.status}"
            )
            if args.notes:
                for note in r.notes:
                    print(f"      {note[:200]}")
        jobs = db.scalar(select(func.count()).select_from(Job))
        open_jobs = db.scalar(select(func.count()).select_from(Job).where(Job.is_open))
        links = db.scalar(select(func.count()).select_from(JobSource))
        print(f"database: {jobs} jobs ({open_jobs} open), {links} job-source links")
    return 0


if __name__ == "__main__":
    sys.exit(main())
