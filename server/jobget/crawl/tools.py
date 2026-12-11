"""Tools the navigation agent can call, and the code that runs them.

Every tool takes a required `thought`: the model states why it is acting. That keeps
the model reasoning step by step and makes every trace readable.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from jobget.core.llm import LLMClient, LLMError
from jobget.crawl.browser import Browser, Element, Outcome
from jobget.crawl.change import (
    change_summary,
    changed_lines,
    furniture_shapes,
    judge,
    page_key,
)
from jobget.crawl.netdata import detail_payloads, summarize
from jobget.crawl.policy import Budget, CrawlPolicy
from jobget.crawl.urls import canonical
from jobget.extractors.llm_extract import JobExtraction, extract_detail


def _tool(name: str, desc: str, props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {
                "type": "object",
                "properties": {
                    "thought": {
                        "type": "string",
                        "description": "Your reasoning: what you see, what you expect this to do.",
                    },
                    **props,
                },
                "required": ["thought", *required],
            },
        },
    }


TOOLS = [
    _tool(
        "click",
        "Click an element on the current page and stay where it leads. Optionally click only "
        "the part of it showing `text` (e.g. the job title inside a card).",
        {"element": {"type": "integer"}, "text": {"type": "string"}},
        ["element"],
    ),
    _tool(
        "open_url",
        "Load a URL on this site (e.g. an href you saw, or a page you reason exists).",
        {"url": {"type": "string"}},
        ["url"],
    ),
    _tool("scroll", "Scroll to the bottom to load lazy content or reveal more items.", {}, []),
    _tool("go_back", "Go back to the previous page.", {}, []),
    _tool(
        "hover",
        "Move the mouse over an element without clicking, for menus that open on hover. "
        "The new observation shows what appeared.",
        {"element": {"type": "integer"}},
        ["element"],
    ),
    _tool(
        "find_elements",
        "Search ALL elements on the current page (not only the ones shown) by keyword.",
        {"keyword": {"type": "string"}},
        ["keyword"],
    ),
    _tool(
        "collect_jobs",
        "Resolve list items that each open ONE job posting into their detail URLs, and add "
        "them to the results. Pass the element indexes of the job items on the current page. "
        "click_on='title' clicks each item's first text segment instead of the whole card.",
        {
            "elements": {"type": "array", "items": {"type": "integer"}},
            "click_on": {"type": "string", "enum": ["card", "title"]},
        },
        ["elements"],
    ),
    _tool(
        "network_data",
        "Show JSON data the current page has loaded in the background (its own API calls), "
        "summarized: where the biggest list is, its fields, and sample items. Use it when job "
        "items have no links: the IDs needed to build detail URLs are usually there.",
        {"keyword": {"type": "string", "description": "Optional filter on the API URL."}},
        [],
    ),
    _tool(
        "add_job_urls",
        "Add detail-page URLs you worked out yourself (e.g. built from IDs in network_data). "
        "Inspect one with inspect_job first to prove the URL pattern is right.",
        {"urls": {"type": "array", "items": {"type": "string"}}},
        ["urls"],
    ),
    _tool(
        "inspect_job",
        "Open a collected URL and extract the job from it, to check it really is a single "
        "job posting. Use it on one or two results before finishing.",
        {"url": {"type": "string"}},
        ["url"],
    ),
    _tool(
        "finish",
        "End this site.",
        {
            "outcome": {
                "type": "string",
                "enum": ["ok", "partial", "blocked", "no_jobs", "gave_up"],
            },
            "summary": {"type": "string", "description": "What worked or why it failed."},
        },
        ["outcome", "summary"],
    ),
]


@dataclass
class Candidate:
    url: str
    text: str  # the list item's label
    sig: str  # structural signature of the list item
    list_url: str
    how: str  # href | new_tab | navigated | model
    click_on: str = "card"  # card | title


def title_of(label: str) -> str:
    """First text segment of an element label: usually the job title in a card."""
    return label.split(" | ", 1)[0].strip()[:40]


@dataclass
class Inspection:
    url: str
    ok: bool
    extraction: dict[str, Any] | None
    text: str
    title: str
    error: str | None = None
    tokens: int = 0
    text_hash: str = ""
    unchanged: bool = False  # content seen before: extraction reused, not re-run
    known_hash: str = ""  # the stored hash this page matches, when it differs only in furniture


@dataclass
class SiteState:
    seed: str
    candidates: dict[str, Candidate] = field(default_factory=dict)
    inspections: dict[str, Inspection] = field(default_factory=dict)
    resolves: int = 0
    finished: dict[str, str] | None = None
    internal_errors: list[str] = field(default_factory=list)
    history: list[str] = field(default_factory=list)  # "tool(args) -> effect"
    finish_refused: bool = False
    dead_ends: set[tuple[str, str, str]] = field(default_factory=set)  # (tool, args, url)
    extract_tokens: int = 0
    # change check: content hash -> the extraction stored for it last time ({}: a page known
    # not to be a posting; None: never seen)
    known: Callable[[str], dict[str, Any] | None] | None = None
    # this source's stored page for a URL: (hash, page text, extraction), or None
    previous: Callable[[str], tuple[str, str | None, dict[str, Any] | None] | None] | None = None
    noise: set[str] = field(default_factory=set)  # furniture line shapes left out of hashes
    # detail URL -> what the list showed for it (card text or list data record)
    cards: dict[str, str] = field(default_factory=dict)
    changes: list[str] = field(default_factory=list)  # why stored pages count as changed
    unchanged: int = 0
    clicked: dict[str, "Candidate"] = field(default_factory=dict)  # URL a click led to
    # in-page clicks that changed the page: (url, element text, element sig). A list that
    # only shows jobs after "搜索" or a tab is clicked keeps those clicks in its recipe.
    page_clicks: list[tuple[str, str, str]] = field(default_factory=list)


def looks_like_posting(ext: JobExtraction) -> bool:
    return bool(ext.title) and ext.confidence >= 0.5 and bool(ext.description or ext.requirements)


class Toolbox:
    def __init__(
        self,
        browser: Browser,
        policy: CrawlPolicy,
        llm: LLMClient,
        state: SiteState,
        budget: Budget,
    ) -> None:
        self.b, self.policy, self.llm, self.state, self.budget = browser, policy, llm, state, budget
        self.handlers: dict[str, Callable[[dict[str, Any]], str]] = {
            "click": self.click,
            "open_url": self.open_url,
            "scroll": self.scroll,
            "go_back": self.go_back,
            "hover": self.hover,
            "find_elements": self.find_elements,
            "collect_jobs": self.collect_jobs,
            "inspect_job": self.inspect_job,
            "network_data": self.network_data,
            "add_job_urls": self.add_job_urls,
            "finish": self.finish,
        }

    def run(self, name: str, args: dict[str, Any]) -> str:
        h = self.handlers.get(name)
        if h is None:
            return f"ERROR: unknown tool {name!r}"
        if "_invalid_json" in args:
            return "ERROR: your arguments were not valid JSON; call the tool again."
        key = (name, json.dumps(args, sort_keys=True, ensure_ascii=False), self.b.page.url)
        if key in self.state.dead_ends:
            return (
                "REFUSED: you already did exactly this on this page and it had no effect. "
                "Change something: another element, click on its title text, scroll, "
                "network_data, or another page.\n" + self._memory()
            )
        result = self._run(h, name, args)
        effect = result.split("\n", 1)[0][:90]
        self.state.history.append(f"{name}({self._short(args)}) -> {effect}")
        if "no_effect" in effect or effect.startswith("No elements match"):
            self.state.dead_ends.add(key)
        if name == "finish":
            return result
        return result + "\n\n" + self._memory()

    @staticmethod
    def _short(args: dict[str, Any]) -> str:
        return json.dumps(args, ensure_ascii=False)[1:-1][:80]

    def _memory(self) -> str:
        """Recent actions and their effects, so the model does not loop."""
        recent = self.state.history[-8:]
        return "YOUR RECENT ACTIONS (oldest first):\n" + "\n".join(f"- {h}" for h in recent)

    def _run(self, h: Callable[[dict[str, Any]], str], name: str, args: dict[str, Any]) -> str:
        try:
            return h(args)
        except (ValueError, KeyError, TypeError) as e:  # bad arguments: the model can fix them
            return f"ERROR: {type(e).__name__}: {str(e)[:200]}"
        except Exception as e:
            # Anything else is a bug in this harness, not a property of the website. Count it
            # so the loop can stop early and the run is reported as a harness error.
            self.state.internal_errors.append(f"{name}: {type(e).__name__}: {str(e)[:200]}")
            return (
                f"INTERNAL ERROR in the {name} tool ({type(e).__name__}). This is a fault "
                "in the crawler, not the website. Try a different tool."
            )

    # --- helpers ------------------------------------------------------------
    def _page_report(self, outcome: Outcome) -> str:
        head = f"RESULT: {outcome.effect}" + (f" ({outcome.note})" if outcome.note else "")
        if outcome.effect == "blocked":
            return (
                f"{head}\nThis site is refusing automated access. Do not try to get "
                "around it: call finish(outcome=blocked)."
            )
        if outcome.effect == "login_wall":
            return (
                f"{head}\nNever log in. Use go_back and look for pages anyone can read; if "
                "the jobs are only behind the login, call finish(outcome=blocked)."
            )
        if outcome.effect in ("robots", "error", "new_tab", "unreachable"):
            extra = ""
            if outcome.effect == "new_tab":
                extra = (
                    f"\nThe new tab's URL is {outcome.url}. Use open_url to go there, or "
                    "collect_jobs if this element is a job item."
                )
            return head + extra
        obs = self.b.observe()
        if obs.blocked:
            return (
                f"{head}\nBLOCKED: {obs.blocked} at {obs.url}. This site is refusing "
                "automated access. Do not try to get around it: call finish(outcome=blocked)."
            )
        return head + "\n\n" + obs.render()

    def _el(self, idx: Any) -> Element:
        el = self.b.element(int(idx))
        if el is None:
            raise ValueError(f"no element [{idx}] on the current page; observe the latest list")
        return el

    # --- tools --------------------------------------------------------------
    def click(self, a: dict[str, Any]) -> str:
        text = str(a["text"]).strip() if a.get("text") else None
        el, here = self._el(a["element"]), self.b.page.url
        out = self.b.click(el, text)
        if out.effect in ("new_tab", "navigated") and out.url and out.url != here:
            # Remember where a URL came from: if the model later adds it as a job, the
            # harness knows it is a list item it can replay, not a URL the model made up.
            how = out.effect
            self.state.clicked[out.url] = Candidate(
                out.url, el.text, el.sig, here, how, "title" if text else "card"
            )
        elif out.effect == "changed" and not text:
            self.state.page_clicks.append((here, el.text, el.sig))
        return self._page_report(out)

    def hover(self, a: dict[str, Any]) -> str:
        return self._page_report(self.b.hover(self._el(a["element"])))

    def open_url(self, a: dict[str, Any]) -> str:
        url = str(a["url"])
        if not self.policy.on_site(url):
            return (
                f"REFUSED: {url} is not on this site. Stay on the site you were given "
                "(and hosts it links you to)."
            )
        return self._page_report(self.b.goto(url))

    def scroll(self, a: dict[str, Any]) -> str:
        return self._page_report(self.b.scroll())

    def go_back(self, a: dict[str, Any]) -> str:
        return self._page_report(self.b.back())

    def find_elements(self, a: dict[str, Any]) -> str:
        kw = str(a["keyword"]).lower()
        obs = self.b.obs or self.b.observe()
        hits = [e for e in obs.elements if kw in e.text.lower() or kw in (e.href or "").lower()]
        if not hits:
            return f"No elements match {kw!r} ({len(obs.elements)} elements on the page)."
        lines = [f"{len(hits)} elements match {kw!r}:"]
        lines += [
            f"[{e.idx}] {e.kind} | {e.text}" + (f" | {e.href}" if e.href else "") for e in hits[:60]
        ]
        return "\n".join(lines)

    def collect_jobs(self, a: dict[str, Any]) -> str:
        list_url = self.b.page.url
        obs = self.b.obs or self.b.observe()
        wanted = [e for i in a["elements"] if (e := self.b.element(int(i))) is not None]
        click_on = a.get("click_on") or "card"
        if not wanted:
            return "ERROR: none of those indexes exist on the current page."
        lines = []
        for target in wanted:
            if len(self.state.candidates) >= self.budget.want * 2:
                lines.append("(stopped: enough results collected)")
                break
            if self.state.resolves >= self.budget.max_resolves:
                lines.append("(stopped: click budget for resolving items is used up)")
                break
            # Indexes are rebuilt after each navigation; re-find the item by its text.
            cur = self.b.obs or obs
            el = next(
                (e for e in cur.elements if e.text == target.text and e.kind == target.kind), None
            )
            if el is None:
                lines.append(f"- {target.text[:50]!r}: lost after page reload")
                continue
            inner = title_of(el.text) if click_on == "title" else None
            url, how = self.b.resolve(el, inner)
            if el.kind == "click" or inner:
                self.state.resolves += 1
            if url is None:
                lines.append(f"- {target.text[:50]!r}: no URL ({how})")
                continue
            if url.split("#")[0] == list_url.split("#")[0] and "#" not in url:
                lines.append(f"- {target.text[:50]!r}: leads back to this list (not a job)")
                continue
            if url in self.state.candidates:
                lines.append(f"- {target.text[:50]!r}: already collected")
                continue
            self.state.candidates[url] = Candidate(url, el.text, el.sig, list_url, how, click_on)
            lines.append(f"- {target.text[:50]!r} -> {url}")
        if self.b.page.url != list_url:
            self.b.back_to(list_url)
        total = len(self.state.candidates)
        return (
            f"Collected so far: {total} (target {self.budget.want}).\n"
            + "\n".join(lines)
            + "\nYou are back on the list page; element indexes may have changed."
        )

    def network_data(self, a: dict[str, Any]) -> str:
        kw = str(a.get("keyword") or "").lower()
        blocks: list[str] = []
        for resp in reversed(self.b.responses):  # newest first
            if kw and kw not in resp.url.lower():
                continue
            try:
                body = resp.text()
            except Exception:
                continue  # body gone after navigation
            summary = summarize(resp.url, body)
            if summary and summary not in blocks:
                blocks.append(summary)
            if len(blocks) >= 4:
                break
        if not blocks:
            return (
                f"No JSON lists found in {len(self.b.responses)} background responses"
                + (f" matching {kw!r}" if kw else "")
                + ". The data may be in the HTML, or loaded after an interaction."
            )
        return "BACKGROUND JSON (newest first):\n" + "\n".join(blocks)

    def _provenance(self, url: str) -> "Candidate | None":
        for seen, cand in self.state.clicked.items():
            if seen == url or (seen.startswith(url) and seen[len(url) : len(url) + 1] in "&#/"):
                return cand
        return None

    def add_job_urls(self, a: dict[str, Any]) -> str:
        here = self.b.page.url
        lines = []
        for raw in a["urls"][: self.budget.want * 2]:
            url = str(raw).strip()
            if not self.policy.on_site(url):
                lines.append(f"- {url}: refused, not on this site")
            elif url in self.state.candidates:
                lines.append(f"- {url}: already collected")
            elif prov := self._provenance(url):
                self.state.candidates[url] = Candidate(
                    url, prov.text, prov.sig, prov.list_url, prov.how, prov.click_on
                )
                lines.append(f"- {url}: added (you opened it from the list)")
            else:
                self.state.candidates[url] = Candidate(url, "", "", here, "model", "")
                lines.append(f"- {url}: added (unverified)")
        n_ok = sum(1 for u in self.state.candidates if self.state.inspections.get(u, None))
        return (
            f"Collected so far: {len(self.state.candidates)}. Inspected: {n_ok}.\n"
            + "\n".join(lines)
            + "\nURLs you built yourself must be checked: inspect_job one of them."
        )

    def inspect_job(self, a: dict[str, Any]) -> str:
        url = str(a["url"])
        if url in self.state.inspections:
            ins = self.state.inspections[url]
        else:
            if len(self.state.inspections) >= self.budget.max_inspections:
                return "REFUSED: inspection budget used up. Decide from what you have."
            here = self.b.page.url
            ins = self.inspect(url)
            if here != self.b.page.url:
                self.b.back_to(here)
        if ins.error:
            return f"Could not inspect {url}: {ins.error}"
        e = ins.extraction or {}
        if not ins.ok:
            preview = ins.text[:400].replace("\n", " / ")
            return (
                f"DOES NOT LOOK LIKE ONE JOB POSTING (title={e.get('title')!r}, "
                f"confidence={e.get('confidence')}, "
                f"description={'yes' if e.get('description') else 'no'}, "
                f"requirements={len(e.get('requirements') or [])})\n"
                f"Page text ({len(ins.text)} chars) starts: {preview}\n"
                "Ask yourself: is this a different kind of page (event, news, list), is the "
                "content still missing, or is this the wrong URL for the item?"
            )
        return (
            f"{'LOOKS LIKE ONE JOB POSTING' if ins.ok else 'DOES NOT LOOK LIKE ONE JOB POSTING'}\n"
            f"company={e.get('company')!r} title={e.get('title')!r} type={e.get('job_type')} "
            f"cities={e.get('cities')} deadline={e.get('deadline')} "
            f"confidence={e.get('confidence')}\n"
            f"requirements: {len(e.get('requirements') or [])} items; "
            f"page text {len(ins.text)} chars"
        )

    def inspect(self, url: str) -> Inspection:
        """Load a detail page and extract it. Also used after the agent finishes."""
        h = ""
        out = self.b.goto(url)
        if out.effect != "navigated":
            ins = Inspection(url, False, None, "", "", error=f"{out.effect}: {out.note}")
        else:
            obs = self.b.observe()
            if obs.blocked:
                ins = Inspection(url, False, None, obs.text, obs.title, error=obs.blocked)
            else:
                data = detail_payloads(self._bodies())
                # Hash what a reader sees. Background data carries timestamps and tracking
                # noise that change on every load, which would defeat the change check.
                h = page_key(obs.text, self.state.noise)
                prev = self.state.known(h) if self.state.known else None
                # Seen before (a posting, or {}: known not to be one): no model call.
                if prev is not None:
                    self.state.unchanged += 1
                    ins = Inspection(url, bool(prev), prev or None, obs.text, obs.title)
                    ins.unchanged = True
                elif same := self._furniture_only(url, obs.text):
                    self.state.unchanged += 1
                    ins = Inspection(url, bool(same[1]), same[1] or None, obs.text, obs.title)
                    ins.unchanged, ins.known_hash = True, same[0]
                else:
                    ins = self._extract(url, obs.text, obs.title)
                if not ins.ok and not ins.unchanged:
                    # The page may have fetched its data without rendering it. Give the
                    # extractor that data too (it is part of this page; no new requests).
                    if data:
                        text = f"{obs.text}\n\nDATA THE PAGE LOADED (JSON):\n{data}"
                        retry = self._extract(url, text, obs.title)
                        if retry.ok or not ins.extraction:
                            ins = retry
                            ins.text = obs.text  # what the reader sees, not the data
        ins.text_hash = h
        if ins.ok:
            twin = next(
                (
                    u
                    for u, o in self.state.inspections.items()
                    if canonical(u) != canonical(url) and o.ok and o.text == ins.text
                ),
                None,
            )
            if twin:  # a different URL showing identical content: stale view, not this job
                ins = Inspection(
                    url,
                    False,
                    ins.extraction,
                    ins.text,
                    ins.title,
                    tokens=ins.tokens,
                    error=f"identical content to {twin}: the page did not show this job",
                )
        self.state.inspections[url] = ins
        return ins

    def _bodies(self) -> list[str]:
        return self.b.bodies()

    def _furniture_only(self, url: str, text: str) -> tuple[str, dict[str, Any]] | None:
        """The stored (hash, extraction; {} = not a posting) when this page differs from
        its stored text in furniture only (the model's call); its line shapes then join the
        site's noise."""
        stored = self.state.previous(url) if self.state.previous else None
        if not stored or not stored[1] or stored[2] is None:
            return None
        diff = changed_lines(stored[1], text)
        if diff is None:
            self.state.changes.append(f"{url}: {change_summary(stored[1], text)}")
            return None
        same, tok = judge(self.llm, *diff)
        self.state.extract_tokens += tok
        if not same:
            self.state.changes.append(f"{url}: posting changed: +{diff[1][:2]}")
            return None
        self.state.noise |= furniture_shapes(*diff)
        return stored[0], stored[2]

    def _extract(self, url: str, text: str, title: str) -> Inspection:
        try:
            card = self.state.cards.get(canonical(url))
            ext, res = extract_detail(self.llm, text, url, card=card)
        except (LLMError, ValidationError) as e:
            return Inspection(
                url, False, None, text, title, error=f"extraction failed: {str(e)[:150]}"
            )
        tok = res.input_tokens + res.output_tokens
        self.state.extract_tokens += tok
        return Inspection(
            url, looks_like_posting(ext), ext.model_dump(mode="json"), text, title, tokens=tok
        )

    def finish(self, a: dict[str, Any]) -> str:
        outcome = str(a["outcome"])
        verified = [u for u, i in self.state.inspections.items() if i.ok]
        if outcome == "ok" and not verified and not self.state.finish_refused:
            # Code-enforced invariant: "ok" needs evidence. Refused once; then accepted
            # as partial, so a stubborn model cannot loop forever.
            self.state.finish_refused = True
            return (
                "REFUSED: outcome=ok needs at least one inspect_job result that LOOKS LIKE ONE "
                "JOB POSTING, and you have none. Fix the problem (different URLs, a different "
                "way to open items) or finish with outcome=partial and explain."
            )
        if outcome == "ok" and not verified:
            outcome = "partial"
        self.state.finished = {"outcome": outcome, "summary": str(a.get("summary", ""))}
        return "Finished."
