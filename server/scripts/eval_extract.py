"""Run LLM extraction on data/eval/pages and score it against data/eval/labels.jsonl.

    uv run python scripts/eval_extract.py --provider qwen
    uv run python scripts/eval_extract.py --provider deepseek --prompt extract_detail_v1

Model outputs are cached in data/eval/runs/<provider>-<model>-<prompt>.jsonl, so re-scoring
after a label fix costs nothing. Pass --fresh to call the model again.
Exit code 1 if the overall or deadline accuracy is below the gate (develop.md §15).
"""

import argparse
import json
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from jobget.core.llm import LLMError, get_llm
from jobget.extractors.llm_extract import PROMPT_VERSION, JobExtraction, extract_detail

EVAL_DIR = Path(__file__).resolve().parents[2] / "data" / "eval"
FIELDS = [
    "company",
    "title",
    "job_type",
    "cities",
    "degree",
    "grad_years",
    "deadline",
    "apply_url",
    "salary",
]
# develop.md §15 gates for CI; week 0 target is 90% overall.
GATE_OVERALL = 0.95
GATE_DEADLINE = 0.98

_COMPANY_SUFFIX = re.compile(r"(股份)?有限(责任)?公司|集团|（.*?）|\(.*?\)")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).lower()
    return re.sub(r"[\s\-_~～·•|/\\,，。:：()（）【】\[\]\"'“”]+", "", s)


def as_list(v):  # labels may give several acceptable answers
    return v if isinstance(v, list) else [v]


def field_ok(field: str, gold, got) -> bool:
    if field == "company":
        if got is None:
            return all(g is None for g in as_list(gold))
        g2 = norm(_COMPANY_SUFFIX.sub("", got))
        for g in as_list(gold):
            if g is None:
                continue
            g1 = norm(_COMPANY_SUFFIX.sub("", g))
            if g1 and g2 and (g1 in g2 or g2 in g1):
                return True
        return False
    if field == "title":
        return any(
            (g is None and got is None)
            or (g is not None and got is not None and norm(g) == norm(got))
            for g in as_list(gold)
        )
    if field == "cities":
        return sorted(gold or []) == sorted(got or [])
    if field == "grad_years":
        return (list(gold) if gold else None) == (list(got) if got else None)
    if field == "deadline":
        return (gold or None) == (str(got) if got else None)
    if field == "salary":
        if gold is None or got is None:
            return gold is None and got is None
        return norm(gold) in norm(got) or norm(got) in norm(gold)
    if field == "apply_url":
        return (gold or None) == (got or None)
    return any(g == got for g in as_list(gold))


def row_field_ok(label: dict, field: str, got) -> bool | None:
    """None = not scored for this page (label lists it in "skip")."""
    if field in label.get("skip", ()):
        return None
    golds = [label.get(field)] + list(label.get("alt", {}).get(field, ()))
    return any(field_ok(field, g, got) for g in golds)


def load_jsonl(p: Path) -> dict[str, dict]:
    if not p.exists():
        return {}
    rows = [json.loads(ln) for ln in p.read_text("utf-8").splitlines() if ln.strip()]
    return {r["id"]: r for r in rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="qwen")
    ap.add_argument("--model")
    ap.add_argument("--prompt", default=PROMPT_VERSION)
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument(
        "--labels", default="labels", help="labels file stem in data/eval (e.g. labels_holdout)"
    )
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--show", action="store_true", help="print every wrong field")
    args = ap.parse_args()

    labels = load_jsonl(EVAL_DIR / f"{args.labels}.jsonl")
    pages = {
        p.stem: json.loads(p.read_text("utf-8"))
        for p in sorted((EVAL_DIR / "pages").glob("*.json"))
    }
    ids = [i for i in labels if i in pages]
    if not ids:
        print("no labelled pages found")
        return 1

    llm = get_llm(args.provider, args.model)
    run_file = EVAL_DIR / "runs" / f"{args.labels}-{args.provider}-{llm.model}-{args.prompt}.jsonl"
    run_file.parent.mkdir(exist_ok=True)
    cache = {} if args.fresh else load_jsonl(run_file)
    todo = [i for i in ids if i not in cache]

    def work(pid: str) -> dict:
        page = pages[pid]
        try:
            ext, res = extract_detail(llm, page["text"], page["final_url"], args.prompt)
            return {
                "id": pid,
                "out": ext.model_dump(mode="json"),
                "in_tok": res.input_tokens,
                "out_tok": res.output_tokens,
                "sec": round(res.seconds, 2),
            }
        except (LLMError, ValueError) as e:
            return {"id": pid, "error": str(e)[:300]}

    with ThreadPoolExecutor(args.workers) as pool:
        for row in pool.map(work, todo):
            cache[row["id"]] = row
            print(
                f"  {row['id']} {'ERROR ' + row['error'] if 'error' in row else 'ok'}",
                file=sys.stderr,
            )
    run_file.write_text(
        "".join(json.dumps(cache[i], ensure_ascii=False) + "\n" for i in ids if i in cache),
        encoding="utf-8",
    )

    per_field = {f: [0, 0] for f in FIELDS}
    failures = 0
    for pid in ids:
        row = cache[pid]
        gold = labels[pid]
        if "error" in row:
            failures += 1
            out = JobExtraction().model_dump(mode="json")
        else:
            out = row["out"]
        for f in FIELDS:
            ok = row_field_ok(gold, f, out.get(f))
            if ok is None:
                continue
            per_field[f][0] += ok
            per_field[f][1] += 1
            if not ok and args.show:
                print(f"  ✗ {pid} {f}: gold={gold.get(f)!r} got={out.get(f)!r}")

    right = sum(v[0] for v in per_field.values())
    total = sum(v[1] for v in per_field.values())
    overall = right / total
    deadline = per_field["deadline"][0] / per_field["deadline"][1]
    tok_in = sum(r.get("in_tok", 0) for r in cache.values())
    tok_out = sum(r.get("out_tok", 0) for r in cache.values())
    secs = [r["sec"] for r in cache.values() if "sec" in r]

    print(f"\n{args.provider} / {llm.model} / {args.prompt}: {len(ids)} pages, {failures} errors")
    for f, (ok, n) in per_field.items():
        print(f"  {f:<11} {ok:>3}/{n:<3} {ok / n:6.1%}")
    print(f"  {'OVERALL':<11} {right:>3}/{total:<3} {overall:6.1%}")
    if secs:
        print(
            f"  tokens in/out: {tok_in}/{tok_out}; median latency {sorted(secs)[len(secs) // 2]}s"
        )
    passed = overall >= GATE_OVERALL and deadline >= GATE_DEADLINE
    print(
        f"  gate (overall ≥{GATE_OVERALL:.0%}, deadline ≥{GATE_DEADLINE:.0%}): "
        f"{'PASS' if passed else 'FAIL'}"
    )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
