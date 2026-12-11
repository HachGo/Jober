"""Run the site harness over seed sites and report how well it did.

    uv run python scripts/discover.py ../data/eval/seeds.txt --provider qwen
    uv run python scripts/discover.py seeds.txt --no-recipe     # force the agent

Writes page snapshots of verified postings to data/eval/pages/ (input for the extraction
eval), recipes to data/recipes/, and the full trace to data/eval/discovery/<run>.json.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from jobget.core.llm import get_llm
from jobget.crawl.browser import Browser
from jobget.crawl.harness import parse_seeds, run_site
from jobget.crawl.policy import Budget, CrawlPolicy
from jobget.extractors.clean import text_hash

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "data" / "eval"
RECIPES = ROOT / "data" / "recipes"
sys.path.insert(0, str(Path(__file__).parent))
from eval_collect import page_id  # noqa: E402


def save_snapshot(seed: str, p) -> str:
    pid = page_id(p.url)
    (EVAL_DIR / "pages").mkdir(parents=True, exist_ok=True)
    snap = {
        "id": pid,
        "source": urlsplit(seed).netloc,
        "url": p.url,
        "final_url": p.url,
        "rendered": True,
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "title": p.title,
        "text_hash": text_hash(p.text),
        "text": p.text,
    }
    (EVAL_DIR / "pages" / f"{pid}.json").write_text(
        json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return pid


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("seeds")
    ap.add_argument("--provider", default="qwen")
    ap.add_argument("--model")
    ap.add_argument("--want", type=int, default=5)
    ap.add_argument("--steps", type=int, default=18)
    ap.add_argument("--no-recipe", action="store_true")
    ap.add_argument("--only", help="substring: run only seeds containing it")
    ap.add_argument("--full", type=int, default=0, help="walk the whole list, up to N items")
    args = ap.parse_args()

    seeds = parse_seeds(Path(args.seeds).read_text())
    if args.only:
        seeds = [s for s in seeds if args.only in s]
    llm = get_llm(args.provider, args.model)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{args.provider}"
    out_file = EVAL_DIR / "discovery" / f"{run_id}.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    budget = Budget(want=args.want, max_steps=args.steps)

    results = []
    policy = CrawlPolicy(seeds[0])
    browser = Browser(policy, executable_path="/usr/bin/google-chrome")
    try:
        for seed in seeds:
            print(f"\n=== {seed}", flush=True)
            run = run_site(
                browser, policy, llm, seed, budget, RECIPES, not args.no_recipe, args.full
            )
            if run.agent:
                for s in run.agent.steps:
                    arg = json.dumps(s.args, ensure_ascii=False)[:70]
                    res = s.result.splitlines()[0][:70] if s.result else ""
                    print(
                        f"  {s.n:>2} {s.tool}({arg})\n      💭 {s.thought[:150]}\n      → {res}",
                        flush=True,
                    )
            for p in run.postings:
                pid = save_snapshot(seed, p) if p.ok and p.text else "-"
                title = (p.extraction or {}).get("title")
                print(f"     {'✓' if p.ok else '✗'} {pid} {title!s:.40} {p.error or ''}")
            print(
                f"  -> [{run.mode}] {run.status}: {run.summary[:160]} "
                f"({run.seconds}s, nav {run.nav_tokens} tok, extract {run.extract_tokens} tok)",
                flush=True,
            )
            results.append(run.to_dict())
            out_file.write_text(json.dumps(results, ensure_ascii=False, indent=1), "utf-8")
    finally:
        browser.close()
        policy.close()

    n = len(results)
    print(f"\n==== Run {run_id}: {n} sites, model {llm.model}")
    for r in results:
        rec = " [recipe saved]" if r["recipe"] and r["mode"] != "recipe" else ""
        print(
            f"  {r['status']:<8} {r['valid_count']}/{len(r['found'])} valid  "
            f"{r['mode']:<6} {r['seed'][:60]}{rec}"
        )
    if args.full:
        print("  coverage (items listed / site's stated total; sample checked across pages):")
        for r in results:
            if not r["listed"]:
                continue
            tot = r["stated_total"]
            cov = f"{r['listed'] / tot:.0%} of {tot}" if tot else "no stated total"
            print(
                f"    {r['seed'][:45]:<45} {r['listed']:>4} items, {r['list_pages']:>2} pages, "
                f"pager={r['pager']:<6} {cov}; urls {len(r['found'])}"
                f"{' (from list data)' if r.get('via_data') else ''}; "
                f"sample {r['valid_count']}/{len(r['postings'])} valid"
            )
    ok = sum(r["status"] == "ok" for r in results)
    found = sum(len(r["found"]) for r in results)
    valid = sum(r["valid_count"] for r in results)
    checked = sum(len(r["postings"]) for r in results)
    nav = sum(r["nav_tokens"] for r in results)
    ext = sum(r["extract_tokens"] for r in results)
    print(
        f"  sites ok: {ok}/{n}; detail URLs found {found}; opened and checked {checked}, "
        f"valid {valid}" + (f" ({valid / checked:.0%})" if checked else "")
    )
    print(f"  tokens: navigation {nav:,}, extraction {ext:,}")
    print(f"  report: {out_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
