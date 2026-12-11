"""Apply the current ingest rules to data stored under earlier ones.

uv run python scripts/repair.py --dry-run     # counts only
uv run python scripts/repair.py --provider deepseek
uv run python scripts/repair.py --provider deepseek --reextract-incomplete  # after a prompt change
"""

import argparse

from jobget.core.db import get_sessionmaker
from jobget.core.llm import get_llm
from jobget.extractors.llm_extract import PROMPT_VERSION
from jobget.pipeline.ingest import model_same_employer
from jobget.pipeline.repair import (
    counts,
    forget_incomplete,
    merge_company_aliases,
    split_same_source_merges,
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--provider")
    ap.add_argument(
        "--reextract-incomplete",
        action="store_true",
        help="next crawl re-extracts jobs missing cities / class with the current prompt",
    )
    args = ap.parse_args()
    db = get_sessionmaker()()
    print("before:", counts(db))
    if args.dry_run:
        return 0
    print("jobs split from same-source merges:", split_same_source_merges(db))
    for drop, keep in merge_company_aliases(db, model_same_employer(get_llm(args.provider))):
        print(f"  company {drop!r} -> {keep!r}")
    if args.reextract_incomplete:
        n = forget_incomplete(db, PROMPT_VERSION)
        print(f"links to re-extract on the next crawl: {n}")
    db.commit()
    print("after:", counts(db))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
