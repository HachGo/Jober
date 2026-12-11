"""Site recipes: what the agent learned, replayable without the model.

A recipe is the list page URL plus how to recognize job items on it (a detail-URL regex
for link items, a structural signature for clickable cards). Scheduled crawls replay the
recipe; if it stops working (site redesign), the harness falls back to the agent, which
re-learns it. The agent pays for navigation once per site, not once per crawl.
"""

import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit

from jobget.crawl.browser import Browser, Observation
from jobget.crawl.tools import SiteState, title_of
from jobget.crawl.urls import canonical

_ID = re.compile(r"\d{3,}|[0-9a-f]{12,}|[A-Za-z0-9_-]{20,}")


@dataclass
class Recipe:
    seed: str
    list_url: str
    detail_pattern: str | None  # regex every detail URL matches
    item_sig: str | None  # structural signature of job items on the list page
    item_kind: str  # link | click
    learned_from: int  # verified examples
    click_on: str = "card"  # card | title
    pager: dict | None = None  # how the list reveals more jobs (pager.Pager as a dict)
    # card lists: how the list's own JSON maps to detail URLs (datalist.Template as a
    # dict; {} = looked for, none found)
    template: dict | None = None
    # clicks that make the list show its jobs (e.g. a search button), replayed only when
    # the list page opens without any: [{"text": ..., "sig": ...}]
    setup: list[dict] | None = None
    # detail-page lines that change on every load (counters, sidebars), by shape: left out
    # of the content hash (crawl.change)
    noise: list[str] | None = None

    @staticmethod
    def path(root: Path, seed: str) -> Path:
        return root / f"{urlsplit(seed).netloc}.json"

    def save(self, root: Path) -> None:
        root.mkdir(parents=True, exist_ok=True)
        Recipe.path(root, self.seed).write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=1), "utf-8"
        )

    @classmethod
    def load(cls, root: Path, seed: str) -> "Recipe | None":
        p = cls.path(root, seed)
        return cls(**json.loads(p.read_text("utf-8"))) if p.exists() else None


class RecipeStore:
    """Where recipes live: files during evaluation, the sources table in production."""

    def load(self, seed: str) -> Recipe | None:
        raise NotImplementedError

    def save(self, recipe: Recipe) -> None:
        raise NotImplementedError


class FileRecipes(RecipeStore):
    def __init__(self, root: Path) -> None:
        self.root = root

    def load(self, seed: str) -> Recipe | None:
        return Recipe.load(self.root, seed)

    def save(self, recipe: Recipe) -> None:
        recipe.save(self.root)


class MemoryRecipes(RecipeStore):
    """One source's recipe held in memory (e.g. loaded from and written back to the DB)."""

    def __init__(self, recipe: Recipe | None = None) -> None:
        self.recipe = recipe

    def load(self, seed: str) -> Recipe | None:
        return self.recipe

    def save(self, recipe: Recipe) -> None:
        self.recipe = recipe


def url_pattern(urls: list[str]) -> str | None:
    """Generalize URLs into one regex by replacing ID-like runs; None if they differ."""
    pats = set()
    for u in urls:
        out, last = [], 0
        for m in _ID.finditer(u):
            out.append(re.escape(u[last : m.start()]))
            out.append(r"\d+" if m.group().isdigit() else r"[\w-]+")
            last = m.end()
        out.append(re.escape(u[last:]))
        pats.add("^" + "".join(out) + "$")
    return pats.pop() if len(pats) == 1 else None


def derive(state: SiteState, verified: list[str]) -> Recipe | None:
    """Build a recipe from verified detail URLs (at least two)."""
    # URLs the model built from API data can't be replayed from the page; skip them.
    cands = [
        state.candidates[u]
        for u in verified
        if u in state.candidates and state.candidates[u].how != "model"
    ]
    if len(cands) < 2:
        # Verified pages share a URL shape; other list items the agent collected (not
        # inspected yet) with that same shape are just as replayable.
        pat = url_pattern(verified)
        if pat:
            rx = re.compile(pat)
            cands += [
                c
                for u, c in state.candidates.items()
                if c.how != "model" and u not in verified and rx.match(u)
            ]
    if len(cands) < 2:
        return None
    list_url = Counter(c.list_url for c in cands).most_common(1)[0][0]
    same_list = [c for c in cands if c.list_url == list_url]
    kind = "link" if all(c.how == "href" for c in same_list) else "click"
    sig = Counter(c.sig for c in same_list).most_common(1)[0][0]
    setup = [{"text": t, "sig": g} for u, t, g in state.page_clicks if u == list_url and g != sig]
    return Recipe(
        seed=state.seed,
        list_url=list_url,
        detail_pattern=url_pattern([c.url for c in same_list]),
        item_sig=sig,
        item_kind=kind,
        learned_from=len(same_list),
        click_on=Counter(c.click_on for c in same_list).most_common(1)[0][0],
        setup=setup[-3:] or None,
    )


def _has_items(obs: Observation, recipe: Recipe) -> bool:
    pat = re.compile(recipe.detail_pattern) if recipe.detail_pattern else None
    return any(
        e.sig == recipe.item_sig or (pat is not None and e.href and pat.match(e.href))
        for e in obs.elements
    )


def open_list(browser: Browser, recipe: Recipe) -> Observation | None:
    """Load the list page; if it shows no jobs, replay the recipe's setup clicks.
    None when the page cannot be loaded or is blocked."""
    if browser.goto(recipe.list_url).effect != "navigated":
        return None
    obs = browser.observe()
    if obs.blocked:
        return None
    for step in recipe.setup or []:
        if _has_items(obs, recipe):
            break
        same = [e for e in obs.elements if e.text == step["text"]]
        el = next((e for e in same if e.sig == step["sig"]), same[0] if same else None)
        if el is None:
            break
        browser.click(el)
        obs = browser.observe()
    for _ in range(2):  # items rendered late (slow API, busy site): look again
        if _has_items(obs, recipe):
            break
        browser.wait(2_000)
        obs = browser.observe()
    return obs


def replay(browser: Browser, recipe: Recipe, want: int) -> list[str]:
    """Collect detail URLs using only the recipe. Empty list = recipe no longer works."""
    obs = open_list(browser, recipe)
    if obs is None:
        return []
    pat = re.compile(recipe.detail_pattern) if recipe.detail_pattern else None
    found: list[str] = []
    if recipe.item_kind == "link":
        for e in obs.elements:
            if e.href and (pat.match(e.href) if pat else e.sig == recipe.item_sig):
                if canonical(e.href) not in found:
                    found.append(canonical(e.href))
            if len(found) >= want:
                break
        return found
    texts = [e.text for e in obs.elements if e.sig == recipe.item_sig][: want + 2]
    for text in texts:
        if len(found) >= want:
            break
        cur = browser.obs or obs
        el = next((e for e in cur.elements if e.text == text), None)
        if el is None:
            continue
        url, _ = browser.resolve(el, title_of(el.text) if recipe.click_on == "title" else None)
        if url and (pat is None or pat.match(url)) and canonical(url) not in found:
            found.append(canonical(url))
    return found
