"""Summaries of the JSON a page loaded, for the model to reason about.

Single-page apps fetch their job lists as JSON. The postings' IDs are there even when
the cards on screen have no links. Showing the model the shape of that data (where the
list is, its fields, a sample item) lets it work out how detail URLs are built, e.g.
"post_detail.html?postid=<postId>", and then test that guess with inspect_job.

Only responses the page itself already received are read: no extra requests are made.
"""

import json
from typing import Any

MAX_BODY = 2_000_000


def _lists_of_objects(node: Any, path: str = "$") -> list[tuple[str, list[dict[str, Any]]]]:
    found: list[tuple[str, list[dict[str, Any]]]] = []
    if isinstance(node, list):
        objs = [x for x in node if isinstance(x, dict)]
        if len(objs) >= 2 and len(objs) >= len(node) // 2:
            found.append((path, objs))
        for i, x in enumerate(node[:3]):
            found += _lists_of_objects(x, f"{path}[{i}]")
    elif isinstance(node, dict):
        for k, v in node.items():
            found += _lists_of_objects(v, f"{path}.{k}")
    return found


_KEY_FIRST = ("id", "url", "link", "href", "code", "no", "name", "title")


def _key_rank(k: str) -> int:
    lk = k.lower()
    return 0 if any(lk.endswith(t) or lk.startswith(t) for t in _KEY_FIRST) else 1


def _compact(item: dict[str, Any], limit: int = 1200) -> str:
    # Identifier-like fields first, so truncation never hides the IDs the model needs.
    item = dict(sorted(item.items(), key=lambda kv: _key_rank(kv[0])))

    def shorten(v: Any) -> Any:
        if isinstance(v, str) and len(v) > 60:
            return v[:60] + "…"
        if isinstance(v, list):
            return [shorten(x) for x in v[:3]] + (["…"] if len(v) > 3 else [])
        if isinstance(v, dict):
            return {k: shorten(x) for k, x in list(v.items())[:8]}
        return v

    text = json.dumps(shorten(item), ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "…"


def summarize(url: str, body: str) -> str | None:
    """One response -> a few lines, or None if it holds no list of objects."""
    if len(body) > MAX_BODY:
        return None
    try:
        data = json.loads(body)
    except ValueError:
        return None
    lists = _lists_of_objects(data)
    if not lists:
        return None
    path, items = max(lists, key=lambda pl: len(pl[1]))
    keys = list(items[0].keys())[:30]
    return (
        f"{url}\n  list at {path}: {len(items)} items; fields: {', '.join(keys)}\n"
        f"  item[0]: {_compact(items[0])}\n  item[1]: {_compact(items[1])}"
    )


def detail_payloads(bodies: list[str], limit: int = 6000) -> str:
    """The page's own JSON that looks like one record (not a list): e.g. a job's detail data.

    Used when a detail page fetched its data but did not render it, so extraction can read
    the same facts the page would have shown.
    """
    picked: list[str] = []
    for body in bodies:
        try:
            data = json.loads(body)
        except ValueError:
            continue
        record = data
        # unwrap {"data": {...}} / {"result": {...}} style envelopes
        for _ in range(3):
            if isinstance(record, dict) and len(record) <= 4:
                inner = [v for v in record.values() if isinstance(v, dict)]
                if len(inner) == 1:
                    record = inner[0]
                    continue
            break
        if not isinstance(record, dict):
            continue
        if _long_strings(record) < 2:  # not content-bearing (config, flags, tracking)
            continue
        picked.append(json.dumps(record, ensure_ascii=False))
    picked.sort(key=len, reverse=True)
    out = "\n".join(picked)
    return out[:limit]


def _long_strings(node: Any, depth: int = 0) -> int:
    """Count prose-like strings anywhere in a record (job duties are often nested, e.g.
    one entry per job direction)."""
    if depth > 6:
        return 0
    if isinstance(node, str):
        return int(len(node) > 20 and not node.startswith(("http", "data:")) and not _code(node))
    if isinstance(node, dict):
        return sum(_long_strings(v, depth + 1) for v in node.values())
    if isinstance(node, list):
        return sum(_long_strings(v, depth + 1) for v in node[:20])
    return 0


def _code(s: str) -> bool:
    """Script or markup rather than prose (e.g. obfuscated tracker code)."""
    return "function" in s or "=>" in s or s.count("{") + s.count(";") > 3
