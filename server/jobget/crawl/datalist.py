"""Learn how a card list's data maps to detail URLs, then read URLs straight from that data.

Card lists (no links) are slow to cover: each card must be clicked to see where it leads.
But the page fetched the list as JSON, and the cards' detail URLs are built from a field of
those records (e.g. post_detail.html?postid=<postId>). After a few cards have been clicked,
the code looks for the record field whose value sits in every clicked URL at the same place.
If one field explains all examples, the template is kept, and every later page yields its
URLs from the data the page loaded anyway: one click per page instead of one per job.

Nothing is guessed: a template must reproduce the URLs that real clicks produced, and on
replay it must yield about as many URLs as the page shows cards, or it is dropped.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from jobget.crawl.netdata import MAX_BODY, _lists_of_objects
from jobget.crawl.urls import canonical


@dataclass
class Template:
    url: str  # detail URL with "{}" where the field's value goes
    field: str  # dotted path inside one record, e.g. "postId" or "base.id"
    keys: list[str] = field(default_factory=list)  # the records' fields: finds the same list again
    # other query parameters that come from the same record (e.g. type=<jobNature>)
    params: dict[str, str] = field(default_factory=dict)

    def build(self, record: dict[str, Any]) -> str | None:
        flat = _flat(record)
        v = flat.get(self.field)
        if v is None or not str(v):
            return None
        url = self.url.replace("{}", str(v), 1)
        if self.params:
            parts = urlsplit(url)
            q = [
                (k, str(flat.get(self.params[k], val)) if k in self.params else val)
                for k, val in parse_qsl(parts.query, keep_blank_values=True)
            ]
            url = urlunsplit(parts._replace(query=urlencode(q)))
        return url

    def urls_from(self, bodies: list[str]) -> list[str]:
        out: list[str] = []
        for records in _record_lists(bodies):
            if not _same_shape(records[0], self.keys):
                continue
            out += [u for r in records if (u := self.build(r))]
        return list(dict.fromkeys(out))

    def entries_from(self, bodies: list[str], limit: int = 800) -> dict[str, str]:
        """Detail URL -> the list's record for that job, compact. The list often states
        what the detail page leaves out (cities, job type, dates)."""
        out: dict[str, str] = {}
        for records in _record_lists(bodies):
            if not _same_shape(records[0], self.keys):
                continue
            for r in records:
                if u := self.build(r):
                    out.setdefault(canonical(u), compact(r)[:limit])
        return out


def compact(record: dict[str, Any]) -> str:
    """A record as short JSON: scalars and lists of scalars, long strings trimmed."""
    keep: dict[str, Any] = {}
    for k, v in _flat(record).items():
        keep[k] = v[:200] if isinstance(v, str) else v
    for k, v in record.items():
        if isinstance(v, list) and v and all(isinstance(x, (str, int)) for x in v):
            keep[k] = v[:10]
    return json.dumps(keep, ensure_ascii=False)


def _record_lists(bodies: list[str]) -> list[list[dict[str, Any]]]:
    lists = []
    for body in bodies:
        if len(body) > MAX_BODY:
            continue
        try:
            data = json.loads(body)
        except ValueError:
            continue
        lists += [objs for _, objs in _lists_of_objects(data)]
    return lists


def _flat(record: dict[str, Any]) -> dict[str, Any]:
    """Scalar fields, one level of nesting deep: {"id": 1, "base.code": "x"}."""
    out: dict[str, Any] = {}
    for k, v in record.items():
        if isinstance(v, (str, int)) and not isinstance(v, bool):
            out[k] = v
        elif isinstance(v, dict):
            for k2, v2 in v.items():
                if isinstance(v2, (str, int)) and not isinstance(v2, bool):
                    out[f"{k}.{k2}"] = v2
    return out


def _same_shape(record: dict[str, Any], keys: list[str]) -> bool:
    if not keys:
        return True
    return len(set(record) & set(keys)) >= 0.8 * len(keys)


def _id_like(v: Any) -> str | None:
    s = str(v)
    if isinstance(v, int) and v < 1000:
        return None  # small numbers (counts, flags) appear in URLs by chance
    return s if len(s) >= 4 and re.fullmatch(r"[A-Za-z0-9_\-]+", s) else None


def _slot(url: str, value: str) -> str | None:
    """The URL with `value` (a whole token) replaced by {}; None if it is not in the URL."""
    m = re.search(rf"(?<![A-Za-z0-9]){re.escape(value)}(?![A-Za-z0-9])", url)
    return url[: m.start()] + "{}" + url[m.end() :] if m else None


def learn_template(examples: list[str], bodies: list[str]) -> Template | None:
    """Find the record field that, put into one fixed URL shape, gives every example.
    Query parameters that equal another field of the same record in every example become
    slots too, so a value that differs between jobs (a job type, a batch) is not frozen."""
    if len(examples) < 2:
        return None
    for records in sorted(_record_lists(bodies), key=len, reverse=True):
        flats = [_flat(r) for r in records]
        for fld in flats[0]:
            shapes, matched, first = set(), [], ""
            for url in examples:
                hit = None
                for f in flats:
                    v = _id_like(f.get(fld))
                    if v and (hit := _slot(url, v)):
                        matched.append(f)
                        break
                if hit is None:
                    break
                shapes.add(_mask(hit))
                first = first or hit
            else:
                if len(shapes) == 1:
                    tpl = Template(first, fld, sorted(records[0]))
                    tpl.params = _param_fields(tpl.url, examples, matched, flats)
                    if all(tpl.build(r) == u for r, u in zip(matched, examples, strict=True)):
                        return tpl
    return None


def _mask(url: str) -> str:
    """The URL with query values other than the slot hidden: they may be slots too."""
    parts = urlsplit(url)
    q = [(k, v if "{}" in v else "*") for k, v in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit(parts._replace(query="&".join(f"{k}={v}" for k, v in q)))


def _param_fields(
    url: str, examples: list[str], matched: list[dict[str, Any]], flats: list[dict[str, Any]]
) -> dict[str, str]:
    out: dict[str, str] = {}
    for name, _ in parse_qsl(urlsplit(url).query, keep_blank_values=True):
        if "{}" in _ or name in out:
            continue
        values = [dict(parse_qsl(urlsplit(u).query)).get(name) for u in examples]
        cands = [
            f
            for f in matched[0]
            if all(str(m.get(f)) == v for m, v in zip(matched, values, strict=True))
            and len({str(x.get(f)) for x in flats}) > 1  # varies between jobs: worth a slot
        ]
        if cands:
            # prefer a field named like the parameter, then the one with fewest values
            cands.sort(
                key=lambda f: (name.lower() not in f.lower(), len({str(x.get(f)) for x in flats}))
            )
            out[name] = cands[0]
    return out
