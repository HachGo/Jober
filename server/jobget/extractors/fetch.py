"""Polite page fetching (develop.md §6 step 1, req SRC-6).

- Obeys robots.txt for our user agent; never logs in.
- At most one request per domain every `min_interval` seconds.
- Plain HTTP first; falls back to a headless browser when the page is JS-rendered
  (little visible text in the raw HTML).
"""

import time
import urllib.robotparser
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from jobget.extractors.clean import visible_text

USER_AGENT = "job_get-bot/0.1 (+https://jobget.cn/bot)"
# Real browsers get served the real page; we identify ourselves in a header too.
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 job_get-bot/0.1"
)
MIN_TEXT_CHARS = 300


class RobotsDisallowed(Exception):
    pass


@dataclass
class Page:
    url: str  # final URL after redirects
    html: str
    rendered: bool  # True if a headless browser produced it
    status: int


class Fetcher:
    def __init__(self, min_interval: float = 3.0, browser_path: str | None = None) -> None:
        self.min_interval = min_interval
        self.browser_path = browser_path
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._http = httpx.Client(
            headers={"User-Agent": BROWSER_UA, "Accept-Language": "zh-CN,zh;q=0.9"},
            follow_redirects=True,
            timeout=20,
        )
        self._pw = None
        self._browser = None

    # --- politeness -------------------------------------------------------
    def _wait_turn(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            delay = self.min_interval - (time.monotonic() - last)
            if delay > 0:
                time.sleep(delay)
        self._last[host] = time.monotonic()

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            rp: urllib.robotparser.RobotFileParser | None = urllib.robotparser.RobotFileParser()
            try:
                self._wait_turn(parts.netloc)
                r = self._http.get(origin + "/robots.txt")
                if r.status_code in (401, 403):
                    rp.disallow_all = True  # type: ignore[union-attr]
                elif r.status_code >= 400:
                    rp.allow_all = True  # type: ignore[union-attr]
                else:
                    rp.parse(r.text.splitlines())  # type: ignore[union-attr]
            except httpx.HTTPError:
                rp = None  # unreachable robots.txt: treat as allowed, like most crawlers
            self._robots[origin] = rp
        rp = self._robots[origin]
        return rp is None or rp.can_fetch("job_get-bot", url)

    # --- fetching ---------------------------------------------------------
    def fetch(self, url: str, render: bool | None = None) -> Page:
        """render=None: auto (HTTP first, browser if the text is too thin)."""
        if not self.allowed(url):
            raise RobotsDisallowed(url)
        host = urlsplit(url).netloc
        if render is not True:
            self._wait_turn(host)
            r = self._http.get(url)
            page = Page(str(r.url), r.text, rendered=False, status=r.status_code)
            if render is False or len(visible_text(r.text)) >= MIN_TEXT_CHARS:
                return page
        self._wait_turn(host)
        return self._render(url)

    def _render(self, url: str) -> Page:
        if self._browser is None:
            from playwright.sync_api import sync_playwright

            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(
                headless=True, executable_path=self.browser_path
            )
        ctx = self._browser.new_context(user_agent=BROWSER_UA, locale="zh-CN")
        try:
            p = ctx.new_page()
            resp = p.goto(url, wait_until="domcontentloaded", timeout=30_000)
            try:
                p.wait_for_load_state("networkidle", timeout=10_000)
            except Exception:
                pass  # long-polling pages never go idle; what we have is enough
            return Page(p.url, p.content(), rendered=True, status=resp.status if resp else 0)
        finally:
            ctx.close()

    def close(self) -> None:
        self._http.close()
        if self._browser is not None:
            self._browser.close()
        if self._pw is not None:
            self._pw.stop()
