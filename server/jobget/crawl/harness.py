"""Site harness: recipe replay first, the agent when needed, then verified extraction.

run_site(seed) -> SiteRun
  1. load the site's recipe; replay it (no model navigation)
  2. recipe missing or broken -> run the agent (it re-learns the site: self-healing)
  3. open each collected detail page and extract it; keep the real postings
  4. save a recipe from the verified postings
"""

import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from jobget.core.llm import LLMClient
from jobget.crawl.agent import AgentRun, run_agent
from jobget.crawl.browser import Browser
from jobget.crawl.datalist import Template
from jobget.crawl.pager import (
    MAX_PAGES,
    Pager,
    enumerate_items,
    learn_data_template,
    learn_pager,
    links_suffice,
    resolve_items,
)
from jobget.crawl.policy import Budget, CrawlPolicy
from jobget.crawl.recipe import FileRecipes, Recipe, RecipeStore, derive, replay
from jobget.crawl.tools import Inspection, SiteState, Toolbox
from jobget.crawl.urls import canonical


@dataclass
class SiteRun:
    seed: str
    mode: str = ""  # recipe | agent | agent (recipe broken)
    status: str = ""  # ok | partial | blocked | robots | unreachable | no_jobs | failed | error
    # | harness_error
    summary: str = ""
    found: list[str] = field(default_factory=list)
    postings: list[Inspection] = field(default_factory=list)
    agent: AgentRun | None = None
    recipe: Recipe | None = None
    nav_tokens: int = 0
    extract_tokens: int = 0
    seconds: float = 0.0
    # coverage (full mode): every job item the list shows, across all its pages
    listed: int = 0
    list_pages: int = 0
    stated_total: int | None = None
    pager: str = ""
    via_data: bool = False  # card URLs read from the list's JSON instead of clicking
    complete: bool = False  # the whole list was walked and every item resolved to a URL

    @property
    def valid(self) -> list[Inspection]:
        return [p for p in self.postings if p.ok]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for p in d["postings"]:
            p.pop("text", None)  # page text is stored in the snapshot files
        d["valid_count"] = len(self.valid)
        return d


def run_site(
    browser: Browser,
    policy: CrawlPolicy,
    llm: LLMClient,
    seed: str,
    budget: Budget,
    recipes: RecipeStore | Path | None = None,
    use_recipe: bool = True,
    full: int = 0,
    state: SiteState | None = None,
) -> SiteRun:
    """full > 0: after finding the site, walk its whole list (up to `full` items) and
    verify a sample spread across the pages."""
    start = time.monotonic()
    run = SiteRun(seed=seed)
    policy.reset(seed)
    browser.new_page()
    state = state or SiteState(seed=seed)
    if isinstance(recipes, Path):
        recipes = FileRecipes(recipes)
    try:
        _run(browser, policy, llm, seed, budget, recipes, use_recipe, run, state)
        if full and run.recipe and run.status in ("ok", "partial"):
            _cover(browser, policy, llm, budget, recipes, run, state, full)
    except Exception as e:  # one site failing must not stop a batch
        run.status, run.summary = "error", f"{type(e).__name__}: {str(e)[:200]}"
    run.extract_tokens = state.extract_tokens
    run.seconds = round(time.monotonic() - start, 1)
    return run


def _run(browser, policy, llm, seed, budget, recipes, use_recipe, run, state) -> None:
    recipe = recipes.load(seed) if (recipes and use_recipe) else None
    if recipe:
        urls = replay(browser, recipe, budget.want)
        if len(urls) >= min(2, budget.want):
            run.mode, run.found, run.recipe = "recipe", urls, recipe
        else:
            run.mode = "agent (recipe broken)"
    if not run.found:
        run.mode = run.mode or "agent"
        out = browser.goto(seed)
        if out.effect in ("robots", "blocked", "unreachable", "login_wall"):
            run.status = "blocked" if out.effect == "login_wall" else out.effect
            run.summary = out.note
            return
        if out.effect != "navigated":
            run.status, run.summary = "error", out.note
            return
        run.agent = run_agent(browser, policy, llm, state, budget)
        run.nav_tokens = run.agent.tokens
        if run.agent.stop_reason == "harness error":
            run.status = "harness_error"
            run.summary = "; ".join(state.internal_errors[:3])
            return
        run.found = list(state.candidates)[: budget.want]
        fin = state.finished or {}
        run.summary = fin.get("summary") or run.agent.stop_reason
        if not run.found:
            run.status = {"blocked": "blocked", "no_jobs": "no_jobs"}.get(
                fin.get("outcome", ""), "failed"
            )
            return

    # Verify every collected page by extracting it (reuses the agent's inspections).
    box = Toolbox(browser, policy, llm, state, budget)
    for url in run.found:
        run.postings.append(state.inspections.get(url) or box.inspect(url))
    if run.mode == "recipe" and not run.valid:
        # Boards that list notices next to jobs may start with notices: before calling the
        # recipe broken, look further down the same list once.
        more = [u for u in replay(browser, run.recipe, budget.want * 2) if u not in run.found]
        run.postings += [box.inspect(u) for u in more[: budget.want]]
        run.found += more[: budget.want]
    n_valid = len(run.valid)
    run.status = "ok" if n_valid >= min(3, budget.want) else ("partial" if n_valid else "failed")
    if run.mode != "recipe" and recipes:
        new = derive(state, [p.url for p in run.valid])
        if new:
            recipes.save(new)
            run.recipe = new


def walk_complete(listed: int, pages: int, urls: int, cap: int) -> bool:
    """The whole list was seen, so a stored job it no longer shows may be gone. An empty
    walk saw nothing (a slow page, a changed layout): it never says that jobs are gone."""
    return 0 < listed < cap and pages < MAX_PAGES and urls >= listed


def _cover(browser, policy, llm, budget, recipes, run, state, cap) -> None:
    recipe = run.recipe
    if recipe.pager is None:
        pager, tokens = learn_pager(browser, llm, recipe)
        run.nav_tokens += tokens
        recipe.pager = asdict(pager)
        if recipes:
            recipes.save(recipe)
    if recipe.item_kind != "link" and recipe.template is None:
        if links_suffice(browser, recipe):
            recipe.template = {}
        else:
            tpl = learn_data_template(browser, recipe)
            recipe.template = asdict(tpl) if tpl else {}
        if recipes:
            recipes.save(recipe)
    pager = Pager(**recipe.pager)
    template = Template(**recipe.template) if recipe.template else None
    pages, via_data = enumerate_items(browser, recipe, pager, cap, template, state.cards)
    run.pager, run.stated_total = pager.kind, pager.total
    run.list_pages, run.listed = len(pages), sum(len(p) for p in pages)
    run.via_data = via_data
    if via_data:  # the keys already are detail URLs
        urls = [u for p in pages for u in p][:cap]
    else:
        urls = resolve_items(browser, recipe, pager, pages, cap, state.cards)
    run.complete = walk_complete(run.listed, len(pages), len(urls), cap)
    if not urls:
        return
    # verify a sample spread over the whole list, so later pages are checked too
    known = {p.url for p in run.postings}
    step = max(1, len(urls) // budget.want)
    sample = [u for u in urls[::step] if u not in known][: budget.want]
    box = Toolbox(browser, policy, llm, state, budget)
    checked = [box.inspect(u) for u in sample]
    run.postings += checked
    if via_data and checked and sum(p.ok for p in checked) < 2 * len(checked) / 3:
        # URLs built from the data lead to non-postings: the template is wrong for some
        # jobs. Drop it; the next crawl clicks the cards and may learn a better one.
        recipe.template = {}
        if recipes:
            recipes.save(recipe)
    run.found = list(dict.fromkeys([canonical(u) for u in run.found] + urls))


def parse_seeds(text: str) -> list[str]:
    """One URL per line. '#' starts a comment only at line start or after a space, so
    hash-routed URLs such as https://jobs.example.com/#/campus survive."""
    seeds = []
    for ln in text.splitlines():
        s = re.split(r"(?:^|\s)#", ln, maxsplit=1)[0].strip()
        if s:
            seeds.append(s)
    return seeds
