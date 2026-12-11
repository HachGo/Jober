"""Crawl rules, enforced in code so the model cannot talk its way around them (req SRC-6).

- robots.txt is obeyed for every page load;
- loads to one host are paced;
- bot walls (WAF challenges, captchas, 403/429) end the site: we report, never bypass;
- the agent stays on the seed's site (plus hosts the site itself sends it to);
- budgets cap steps, tokens and clicks per site.
"""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from jobget.extractors.fetch import Fetcher

# Phrases a human would see on a bot wall. Matched on visible text, not raw HTML
# (many normal pages ship captcha scripts for their login dialog).
_WALL_TEXT = re.compile(
    r"访问验证|安全验证|人机验证|滑动验证|拖动滑块|请完成验证|访问过于频繁|请求过于频繁|"
    r"verify you are human|are you a robot|access denied|checking your browser",
    re.I,
)
# Challenge pages that render almost nothing: signature in HTML + very little text.
_WALL_HTML = re.compile(r"aliyun_waf|_waf_[0-9a-f]|cf-challenge|challenge-platform|geetest_", re.I)


@dataclass
class Budget:
    max_steps: int = 18  # model turns per site
    max_tokens: int = 250_000  # model tokens per site (input + output)
    max_resolves: int = 20  # clicks spent turning list items into URLs
    max_inspections: int = 4  # detail pages the agent may verify itself
    want: int = 5  # detail pages to collect


def registrable(host: str) -> str:
    """Rough eTLD+1: last two labels, or three for .com.cn-style names."""
    parts = host.lower().split(":")[0].split(".")
    if len(parts) >= 3 and parts[-2] in {"com", "net", "org", "gov", "edu", "ac"}:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


class CrawlPolicy:
    def __init__(self, seed: str, min_interval: float = 3.0) -> None:
        self.fetcher = Fetcher(min_interval=min_interval)
        self.allowed_sites = {registrable(urlsplit(seed).netloc)}
        self.robots_blocked: list[str] = []

    def reset(self, seed: str) -> None:
        self.allowed_sites = {registrable(urlsplit(seed).netloc)}
        self.robots_blocked = []

    def allow_site_of(self, url: str) -> None:
        """The site itself linked/redirected us here (e.g. its ATS on another domain)."""
        self.allowed_sites.add(registrable(urlsplit(url).netloc))

    def on_site(self, url: str) -> bool:
        return registrable(urlsplit(url).netloc) in self.allowed_sites

    def robots_ok(self, url: str) -> bool:
        ok = self.fetcher.allowed(url)
        if not ok:
            self.robots_blocked.append(url)
        return ok

    def pace(self, url: str) -> None:
        self.fetcher._wait_turn(urlsplit(url).netloc)

    @staticmethod
    def bot_wall(status: int | None, html: str, text: str) -> str | None:
        if status in (401, 403, 429, 451):
            return f"HTTP {status}"
        m = _WALL_TEXT.search(text[:3000])
        if m and len(text) < 3000:
            return f"bot wall ({m.group()})"
        if len(text) < 300 and _WALL_HTML.search(html[:100_000]):
            return "bot wall (challenge page)"
        return None

    def close(self) -> None:
        self.fetcher.close()
