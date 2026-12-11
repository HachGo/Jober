"""Browser mechanics for the agent: load, observe, act, and report what happened.

The model never sees raw HTML. It sees an Observation: visible text plus numbered
elements (links and clickable cards). Every action returns an Outcome describing the
effect (navigated / opened tab / page changed / no effect), so the model can reason
about what to try next. Rules live in CrawlPolicy; this module only applies them.
"""

import re
import time
from dataclasses import dataclass, field
from typing import Any

from playwright.sync_api import Page, Response, Route, sync_playwright

from jobget.crawl.policy import CrawlPolicy
from jobget.extractors.clean import visible_text
from jobget.extractors.fetch import BROWSER_UA

MAX_RESPONSES = 60


_LOGIN = re.compile(
    r"/(login|logon|signin|sign-in|sign_in|passport|sso|cas|oauth\d?|auth)(?=[/.?#]|$)", re.I
)


def login_page(url: str) -> bool:
    """A login / single-sign-on page, judged by its path (the query may name any page)."""
    return bool(_LOGIN.search(url.split("?")[0].split("#")[0].split("://", 1)[-1]))


def _visible(locator: Any) -> bool:
    try:
        return bool(locator.is_visible())
    except Exception:
        return False


def _clicked(error: str) -> bool:
    """Playwright timed out *after* performing the click (it was waiting for the navigation
    the click started, which our per-host pacing may hold for a few seconds)."""
    return "click action done" in error


def _covering(error: str) -> str | None:
    """The element that took the click, from Playwright's "<div …> intercepts pointer
    events" message; None when the click failed for another reason."""
    for line in error.splitlines():
        if "intercepts pointer events" in line:
            m = re.search(r"<[^>]{1,120}>", line)
            return m.group(0) if m else "another element"
    return None


_NETWORK_ERRORS = (
    "ERR_CONNECTION",
    "ERR_NAME_NOT_RESOLVED",
    "ERR_TIMED_OUT",
    "ERR_SSL",
    "ERR_CERT",
    "ERR_ADDRESS_UNREACHABLE",
    "ERR_TUNNEL",
    "ERR_EMPTY_RESPONSE",
    "Timeout",
)

# Tag actionable elements with data-jg=<idx>. Pass 1: real links (<a href>). Pass 2: the
# OUTERMOST element with cursor:pointer (cursor is inherited, so that's the card), buttons
# and role=button/link, skipping anything inside or around an element already tagged.
# Numbered in document order. Each gets a structural signature for recipe replay.
_OBSERVE_JS = """() => {
  document.querySelectorAll('[data-jg]').forEach(e => e.removeAttribute('data-jg'));
  const visible = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const label = (el) => (el.innerText || el.getAttribute('aria-label') || el.title || '')
    .replace(/\\s*\\n\\s*/g, ' | ').replace(/\\s+/g, ' ').trim();
  const sig = (el) => { const cls = [...el.classList].filter(c => !/\\d{3,}|active|hover|selected/i
    .test(c)).slice(0, 2).join('.'); const p = el.parentElement;
    const pc = p ? [...p.classList].slice(0, 1).join('.') : '';
    return `${p ? p.tagName.toLowerCase() + (pc ? '.' + pc : '') + '>' : ''}${el.tagName.toLowerCase()}${cls ? '.' + cls : ''}`; };
  const picked = [];
  for (const el of document.querySelectorAll('a[href]')) {
    const h = el.getAttribute('href');
    if (/^(javascript:|mailto:|tel:)/i.test(h) || h === '#' || !visible(el) || !label(el)) continue;
    picked.push([el, 'link', el.href]);
  }
  const tagged = new Set(picked.map(p => p[0]));
  for (const el of document.querySelectorAll('body *')) {
    if (tagged.has(el) || !visible(el)) continue;
    const cur = getComputedStyle(el).cursor;
    const parentCur = el.parentElement ? getComputedStyle(el.parentElement).cursor : '';
    const role = el.getAttribute('role');
    const clickable = (cur === 'pointer' && parentCur !== 'pointer') || el.tagName === 'BUTTON'
      || role === 'button' || role === 'link' || role === 'tab';
    if (!clickable || !label(el)) continue;
    let skip = false;
    for (const t of tagged) { if (t.contains(el) || el.contains(t)) { skip = true; break; } }
    if (skip) continue;
    picked.push([el, 'click', null]); tagged.add(el);
  }
  picked.sort((a, b) => a[0].compareDocumentPosition(b[0]) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1);
  const out = [], seen = new Set();
  for (const [el, kind, href] of picked) {
    const text = label(el).slice(0, 90);
    const key = kind + href + text;
    if (seen.has(key)) continue; seen.add(key);
    el.setAttribute('data-jg', String(out.length));
    out.push({ idx: out.length, kind, text, href, sig: sig(el) });
  }
  return out;
}"""


@dataclass
class Element:
    idx: int
    kind: str  # link | click
    text: str
    href: str | None = None
    sig: str = ""


@dataclass
class Observation:
    url: str
    title: str
    text: str
    elements: list[Element] = field(default_factory=list)
    blocked: str | None = None

    def render(self, max_text: int = 2500, max_elements: int = 150) -> str:
        lines = [f"URL: {self.url}", f"TITLE: {self.title}"]
        if self.blocked:
            lines.append(f"BLOCKED: {self.blocked}")
        lines += [
            "",
            f"VISIBLE TEXT ({len(self.text)} chars, first {max_text}):",
            self.text[:max_text],
        ]
        shown = self.elements[:max_elements]
        lines += [
            "",
            f"ELEMENTS ({len(self.elements)} total, showing {len(shown)}; "
            "use find_elements to search the rest):",
        ]
        for e in shown:
            lines.append(f"[{e.idx}] {e.kind} | {e.text}" + (f" | {e.href}" if e.href else ""))
        return "\n".join(lines)

    def fingerprint(self) -> str:
        return self.url + "|" + str(len(self.text)) + "|" + self.text[:400]


@dataclass
class Outcome:
    effect: (
        str  # navigated | new_tab | changed | no_effect | blocked | robots | unreachable | error
    )
    url: str
    note: str = ""


class Browser:
    def __init__(self, policy: CrawlPolicy, executable_path: str | None = None) -> None:
        self.policy = policy
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True, executable_path=executable_path)
        self.ctx = self._browser.new_context(
            user_agent=BROWSER_UA, locale="zh-CN", viewport={"width": 1366, "height": 900}
        )
        self.ctx.route("**/*", self._guard)
        self.responses: list[Response] = []
        self.page: Page = self._open_page()
        self.last_status: int | None = None
        self.obs: Observation | None = None
        self.nav_requested: str | None = None

    def _open_page(self) -> Page:
        page = self.ctx.new_page()
        page.on("response", self._on_response)
        return page

    def _on_response(self, resp: Response) -> None:
        """Remember the page's own XHR/fetch JSON calls (bodies are read lazily)."""
        if resp.request.resource_type not in ("xhr", "fetch"):
            return
        if "json" not in (resp.headers.get("content-type") or ""):
            return
        self.responses.append(resp)
        del self.responses[:-MAX_RESPONSES]

    def bodies(self) -> list[str]:
        """Bodies of the JSON the current document fetched (read now, never re-requested)."""
        out = []
        for resp in self.responses:
            try:
                out.append(resp.text())
            except Exception:
                continue
        return out

    # Every request passes here; only document loads are policed. The page's own
    # scripts and API calls load normally.
    def _guard(self, route: Route) -> None:
        req = route.request
        if req.is_navigation_request() and req.resource_type == "document":
            url = req.url
            self.nav_requested = url
            if url.startswith("http"):
                if not self.policy.robots_ok(url):
                    route.abort("blockedbyclient")
                    return
                self.policy.pace(url)
        route.continue_()

    def wait(self, ms: int) -> None:
        """Give a slow page more time (e.g. a list that renders its items late)."""
        self.page.wait_for_timeout(ms)
        self._settle()

    def _settle(self, page: Page | None = None) -> None:
        page = page or self.page
        try:
            page.wait_for_load_state("domcontentloaded", timeout=15_000)
            page.wait_for_load_state("networkidle", timeout=8_000)
        except Exception:
            pass  # long-polling pages never go idle
        # Client-side rendering: wait until the amount of visible text stops growing.
        last, stable = -1, 0
        for _ in range(16):  # at most ~6 s
            page.wait_for_timeout(400)
            try:
                n = page.evaluate("document.body ? document.body.innerText.length : 0")
            except Exception:
                break  # navigated away mid-check
            stable = stable + 1 if n == last else 0
            if stable >= 2 and n > 0:
                break
            last = n

    # --- observation --------------------------------------------------------
    def observe(self) -> Observation:
        for attempt in range(3):  # the page may still be navigating (a script redirect)
            try:
                html = self.page.content()
                els = [Element(**e) for e in self.page.evaluate(_OBSERVE_JS)]
                break
            except Exception:
                if attempt == 2:
                    raise
                self._settle()
        text = visible_text(html)
        obs = Observation(self.page.url, self.page.title(), text, els)
        obs.blocked = self.policy.bot_wall(self.last_status, html, text)
        self.obs = obs
        return obs

    def element(self, idx: int) -> Element | None:
        if self.obs is None:
            return None
        return next((e for e in self.obs.elements if e.idx == idx), None)

    # --- actions ------------------------------------------------------------
    def goto(self, url: str) -> Outcome:
        if not url.startswith("http"):
            return Outcome("error", self.page.url, "not an http(s) URL")
        if not self.policy.robots_ok(url):
            return Outcome("robots", self.page.url, f"robots.txt disallows {url}")
        self.responses = []  # background data belongs to the document being loaded
        self.obs = None  # the old observation's element numbers mean nothing on the new page
        try:
            cur = self.page.url
            if "#" in url and url.split("#")[0] == cur.split("#")[0]:
                # Same document (new or even the same #fragment): a hash-routed app keeps
                # its current view (an old job, page 5 of a list). Leave the document so
                # the target loads fresh, like a new visit.
                self.page.goto("about:blank")
            resp = self.page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            self.last_status = resp.status if resp else None
        except Exception as e:
            msg = str(e)
            if "ERR_BLOCKED_BY_CLIENT" in msg:
                return Outcome("robots", self.page.url, "redirected to a robots-disallowed URL")
            if any(k in msg for k in _NETWORK_ERRORS):
                return Outcome("unreachable", url, msg.splitlines()[0][:150])
            return Outcome("error", self.page.url, f"{type(e).__name__}: {msg[:150]}")
        self._settle()
        if self.page.url == "about:blank":
            if self.last_status and self.last_status < 400:
                # The page loaded, then its own script wiped it: automated-browser detection.
                return Outcome("blocked", url, "page loaded, then blanked itself (bot detection)")
            return Outcome("error", url, "page stayed blank (load did not commit)")
        if login_page(self.page.url) and not login_page(url):
            # Never log in: a page behind a login is out of reach, like a bot wall.
            return Outcome("login_wall", self.page.url, "the site sent us to a login page")
        self.policy.allow_site_of(self.page.url)  # followed a redirect from the site itself
        return Outcome("navigated", self.page.url)

    def click(self, el: Element, inner_text: str | None = None) -> Outcome:
        """Click an element, or the smallest part of it showing `inner_text` (e.g. a title)."""
        before_url = self.page.url
        before_fp = self.obs.fingerprint() if self.obs else ""
        if (
            not inner_text
            and el.kind == "link"
            and el.href
            and el.href.split("#")[0] != before_url.split("#")[0]
        ):
            return self.goto(el.href)
        target = self.page.locator(f'[data-jg="{el.idx}"]')
        if inner_text:
            part = target.get_by_text(inner_text, exact=False)
            if part.count() == 0:
                return Outcome("error", before_url, f"no text {inner_text!r} inside [{el.idx}]")
            # the innermost visible match (cards often repeat the title in a hidden copy)
            matches = [part.nth(i) for i in range(part.count() - 1, -1, -1)]
            target = next((m for m in matches if _visible(m)), part.last)
        popups: list[Page] = []

        def on_page(p: Page) -> None:  # one named function: remove_listener needs the same object
            popups.append(p)

        self.ctx.on("page", on_page)
        self.nav_requested = None
        try:
            try:
                target.click(timeout=5_000)
            except Exception as e:
                cover = _covering(str(e))
                if _clicked(str(e)):
                    pass  # the click landed; only waiting for its (paced) navigation timed out
                elif cover is None or not self._click_under_overlay(target):
                    msg = str(e).splitlines()[0][:120]
                    note = f"could not click: {msg}"
                    return Outcome(
                        "error", before_url, note + (f" (covered by {cover})" if cover else "")
                    )
            if not popups:
                self.page.wait_for_timeout(1_000)  # some sites open the tab after a delay
        finally:
            self.ctx.remove_listener("page", on_page)
        if popups:
            new = popups[0]
            try:
                new.wait_for_load_state("domcontentloaded", timeout=10_000)
            except Exception:
                pass
            url = new.url
            for p in popups:
                p.close()
            if url and url != "about:blank":
                return Outcome("new_tab", url, "opened in a new tab (not followed)")
        # A navigation request may sit in the pacing delay for a few seconds: once one was
        # issued, wait for it to land instead of reporting "no effect" too early.
        limit = 15 if self.nav_requested else 2.5
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline and self.page.url == before_url:
            self.page.wait_for_timeout(250)
            if self.nav_requested and limit < 15:
                limit, deadline = 15, time.monotonic() + 15
        self._settle()
        if self.page.url != before_url:
            if login_page(self.page.url):
                return Outcome("login_wall", self.page.url, "this leads to a login page")
            self.policy.allow_site_of(self.page.url)
            return Outcome("navigated", self.page.url)
        now = self.observe()
        if now.fingerprint() != before_fp:
            return Outcome("changed", self.page.url, "same URL, content changed")
        return Outcome("no_effect", self.page.url, "nothing visible changed")

    def _click_under_overlay(self, target: Any) -> bool:
        """A guide, chat bubble or cookie layer sits over the page. Close it the way a
        visitor would (Escape); if it stays, fire the element's own click handler, which
        is what the visitor's click was meant to reach. Never used for bot walls (those
        stop the crawl before any click)."""
        try:
            self.page.keyboard.press("Escape")
            target.click(timeout=2_000)
            return True
        except Exception:
            pass
        try:
            target.evaluate("e => e.click()")
            return True
        except Exception:
            return False

    def resolve(self, el: Element, inner_text: str | None = None) -> tuple[str | None, str]:
        """Find where an element leads without staying there. Returns (url, how)."""
        if el.kind == "link" and el.href and not inner_text:
            return el.href, "href"
        here = self.page.url
        out = self.click(el, inner_text)
        if out.effect == "new_tab":
            return out.url, "new_tab"
        if out.effect == "navigated":
            self.back_to(here)
            return out.url, "navigated"
        if out.effect == "changed":
            return None, "opened in place (no own URL)"
        return None, out.note or out.effect

    def back_to(self, url: str) -> None:
        try:
            self.page.go_back(wait_until="domcontentloaded", timeout=10_000)
            self._settle()
        except Exception:
            pass
        if self.page.url != url:
            self.goto(url)
        self.observe()  # indexes are rebuilt; callers re-find elements by text

    def hover(self, el: Element) -> Outcome:
        before = self.obs.fingerprint() if self.obs else ""
        try:
            self.page.locator(f'[data-jg="{el.idx}"]').hover(timeout=5_000)
        except Exception as e:
            return Outcome("error", self.page.url, f"{type(e).__name__}: {str(e)[:100]}")
        self.page.wait_for_timeout(800)
        now = self.observe()
        return Outcome("changed" if now.fingerprint() != before else "no_effect", self.page.url)

    def scroll(self) -> Outcome:
        before = self.obs.fingerprint() if self.obs else ""
        self.page.mouse.wheel(0, 20_000)
        self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        self.page.wait_for_timeout(1_500)
        self._settle()
        now = self.observe()
        return Outcome("changed" if now.fingerprint() != before else "no_effect", self.page.url)

    def back(self) -> Outcome:
        before = self.page.url
        try:
            self.page.go_back(wait_until="domcontentloaded", timeout=10_000)
            self._settle()
        except Exception as e:
            return Outcome("error", before, str(e)[:100])
        return Outcome("navigated" if self.page.url != before else "no_effect", self.page.url)

    def new_page(self) -> None:
        """Fresh tab for the next site (keeps the browser warm)."""
        self.page.close()
        self.responses = []
        self.page = self._open_page()
        self.obs = None
        self.last_status = None

    def close(self) -> None:
        try:
            self._browser.close()
        finally:
            self._pw.stop()
