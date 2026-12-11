"""Which sources to crawl, and crawling a batch of them with one browser."""

import logging
import traceback
from collections.abc import Iterable
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobget.core.config import get_settings
from jobget.core.llm import LLMClient, get_llm
from jobget.crawl.browser import Browser
from jobget.crawl.policy import CrawlPolicy
from jobget.crawl.recipe import RecipeStore
from jobget.domain.models import Source
from jobget.pipeline.ingest import CrawlReport, crawl_source

log = logging.getLogger(__name__)
CRAWLABLE = ("active", "alert")  # broken/blocked/robots wait for a person


def import_seeds(
    db: Session, urls: Iterable[str], kind: str = "seed", recipes: RecipeStore | None = None
) -> list[Source]:
    """Add seed URLs as sources (existing ones are kept as they are). A recipe already
    learned for a seed (e.g. during evaluation) comes along, so its first crawl needs no
    agent; a source without one is learned by the agent on its first crawl."""
    out = []
    for url in urls:
        src = db.scalar(select(Source).where(Source.url == url))
        if src is None:
            src = Source(url=url, kind=kind)
            db.add(src)
        if src.recipe is None and recipes and (rec := recipes.load(url)):
            src.recipe = asdict(rec)
        out.append(src)
    db.commit()
    return out


MAX_BACKOFF = 8  # a failing source waits at most 8 intervals


def next_due(src: Source) -> datetime | None:
    """When the source should be crawled next. Each failure in a row doubles the wait, so
    a site the harness cannot read yet stops costing a full agent run every interval."""
    if src.last_crawled_at is None:
        return None
    wait = src.interval_min * min(2 ** (src.fail_count or 0), MAX_BACKOFF)
    return src.last_crawled_at + timedelta(minutes=wait)


def due_sources(db: Session, now: datetime | None = None) -> list[Source]:
    now = now or datetime.now(UTC)
    due = []
    for src in db.scalars(select(Source).where(Source.status.in_(CRAWLABLE))):
        nxt = next_due(src)
        if nxt is None or nxt <= now:
            due.append(src)
    return due


def crawl_batch(
    db: Session, sources: list[Source], llm: LLMClient | None = None, cap: int | None = None
) -> list[CrawlReport]:
    """Crawl sources one after another in one browser. One failing source never stops the
    batch: its error is recorded on the source."""
    if not sources:
        return []
    s = get_settings()
    llm = llm or get_llm()
    policy = CrawlPolicy(sources[0].url)
    browser = Browser(policy, executable_path=s.browser_path)
    reports = []
    try:
        for src in sources:
            try:
                reports.append(crawl_source(db, src, browser, policy, llm, cap or s.crawl_cap))
            except Exception as e:  # noqa: BLE001 - recorded on the source, batch goes on
                db.rollback()
                src.fail_count += 1
                where = traceback.extract_tb(e.__traceback__)[-1]
                src.last_error = (
                    f"crawler error: {type(e).__name__}: {str(e)[:250]} "
                    f"(at {Path(where.filename).name}:{where.lineno})"
                )
                log.exception("crawling %s failed", src.url)
                db.commit()
                reports.append(CrawlReport(str(src.id), status="error", notes=[src.last_error]))
    finally:
        browser.close()
    return reports
