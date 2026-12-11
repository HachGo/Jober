"""Change check: is this detail page still the posting stored last time?

A page's content hash decides whether the extraction model runs again. Some pages carry
furniture that changes on every load (view counters, "updated" stamps, the latest-news
sidebar), which would make every page look edited. When a page differs from its stored
text in only a few lines, the model judges those lines once: furniture or the posting
itself. Furniture lines are remembered by their shape (digits masked) and left out of the
hash from then on, so the same question is not asked again for that site.
"""

import difflib
import re

from jobget.core.llm import LLMClient, LLMError
from jobget.extractors.clean import text_hash

MAX_CHANGED_LINES = 8  # more than this is an edit, or a page redesign: extract again
MIN_SIMILARITY = 0.9  # character similarity of the two loads

NOISE_PROMPT = """Two loads of the same job posting page differ only in the lines below.
Decide whether the change is page furniture (view or visit counters, the current time, a
"latest news" or "related jobs" list, ads, share widgets) or a change to the posting itself
(anything about the job: title, duties, requirements, pay, places, application dates,
contacts, how to apply). If unsure, say the posting changed.
Return JSON: {"thought": "...", "posting_changed": true|false}"""


def shape(line: str) -> str:
    """A line with its numbers masked: '浏览次数：2866' and '浏览次数：2868' share a shape."""
    return re.sub(r"\d+", "#", line.strip())


def specific(sh: str) -> bool:
    """A shape with words in it. A bare number or date shape would also match lines of
    the posting (pay, dates), so it is never treated as furniture."""
    return len(re.findall(r"[^\W\d_]", sh)) >= 2


def page_key(text: str, noise: set[str]) -> str:
    """The content hash, leaving out this site's known furniture lines."""
    return text_hash("\n".join(ln for ln in text.splitlines() if shape(ln) not in noise))


def changed_lines(old: str, new: str) -> tuple[list[str], list[str]] | None:
    """(removed, added) lines, or None when the change is too large to be furniture."""
    removed, added = [], []
    for ln in difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0):
        if ln.startswith(("---", "+++", "@@")):
            continue
        (removed if ln.startswith("-") else added).append(ln[1:])
    lines = [ln for ln in removed + added if ln.strip()]
    if not lines or len(lines) > MAX_CHANGED_LINES:
        return None
    if difflib.SequenceMatcher(None, old, new, autojunk=False).quick_ratio() < MIN_SIMILARITY:
        return None
    return removed, added


def judge(llm: LLMClient, removed: list[str], added: list[str]) -> tuple[bool, int]:
    """The model's verdict: (only furniture changed, tokens used). Errors count as an edit,
    so the page is extracted again rather than kept stale."""
    body = "BEFORE:\n" + "\n".join(removed) + "\n\nAFTER:\n" + "\n".join(added)
    try:
        res = llm.json(NOISE_PROMPT, body)
    except LLMError:
        return False, 0
    return res.data.get("posting_changed") is False, res.input_tokens + res.output_tokens


def furniture_shapes(removed: list[str], added: list[str]) -> set[str]:
    return {sh for ln in removed + added if ln.strip() and specific(sh := shape(ln))}


def change_summary(old: str, new: str) -> str:
    """A short account of a large change, for the crawl report."""
    a, b = old.splitlines(), new.splitlines()
    added = [ln for ln in b if ln not in set(a)]
    removed = [ln for ln in a if ln not in set(b)]
    first = (added or removed or [""])[0][:80]
    return f"-{len(removed)} +{len(added)} lines, e.g. {first!r}"
