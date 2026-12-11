"""Snapshot job detail pages into data/eval/pages/ for the extraction eval.

    uv run python scripts/eval_collect.py urls.txt

urls.txt: one URL per line; optional "source<TAB>url". Already-collected URLs are skipped.
Each snapshot stores the cleaned text the LLM sees, so the eval runs offline and repeatably.
"""

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from jobget.extractors.clean import page_title, text_hash, visible_text
from jobget.extractors.fetch import Fetcher, RobotsDisallowed

EVAL_DIR = Path(__file__).resolve().parents[2] / "data" / "eval"
PAGES = EVAL_DIR / "pages"


def page_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:10]


def main(list_file: str) -> None:
    PAGES.mkdir(parents=True, exist_ok=True)
    rows = []
    for line in Path(list_file).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        source, _, url = line.rpartition("\t")
        rows.append((source or "", url))
    f = Fetcher(min_interval=3.0, browser_path="/usr/bin/google-chrome")
    try:
        for source, url in rows:
            pid = page_id(url)
            out = PAGES / f"{pid}.json"
            if out.exists():
                continue
            try:
                page = f.fetch(url)
            except RobotsDisallowed:
                print(f"robots-disallowed {url}")
                continue
            except Exception as e:  # keep going; report at the end
                print(f"error {url}: {type(e).__name__} {str(e)[:120]}")
                continue
            text = visible_text(page.html)
            out.write_text(
                json.dumps(
                    {
                        "id": pid,
                        "source": source,
                        "url": url,
                        "final_url": page.url,
                        "status": page.status,
                        "rendered": page.rendered,
                        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
                        "title": page_title(page.html),
                        "text_hash": text_hash(text),
                        "text": text,
                    },
                    ensure_ascii=False,
                    indent=1,
                ),
                encoding="utf-8",
            )
            print(f"ok {pid} chars={len(text)} rendered={page.rendered} {url}")
    finally:
        f.close()


if __name__ == "__main__":
    main(sys.argv[1])
