"""Bring stored data in line with the current ingest rules, after a rule changes.

- split_same_source_merges: two URLs of one source are two postings. Jobs that earlier
  rules merged from one source get one job per link again.
- merge_company_aliases: the model's same-employer judgment, run over the employers each
  source already lists (ingest only asks it for names it has not seen yet).
"""

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from jobget.domain.models import Company, Job, JobSource, Source
from jobget.pipeline.ingest import SameEmployer, _apply, source_companies


def split_same_source_merges(db: Session) -> int:
    """Returns the number of jobs created."""
    groups: dict[tuple, list[JobSource]] = defaultdict(list)
    for link in db.scalars(select(JobSource).order_by(JobSource.fetched_at)):
        groups[(link.job_id, link.source_id)].append(link)
    made = 0
    for links in groups.values():
        first = db.get(Job, links[0].job_id)
        if len(links) < 2:
            continue
        is_open, seen = first.is_open, first.last_seen or datetime.now(UTC)
        for link in links[1:]:
            job = Job(first_seen=link.fetched_at or seen)
            db.add(job)
            _apply(job, link.extracted or {}, first.company_id, link.last_seen or seen)
            job.is_open = is_open
            db.flush()
            link.job_id = job.id
            made += 1
        _apply(first, links[0].extracted or {}, first.company_id, seen)  # its own content
        first.is_open = is_open
    db.flush()
    return made


def merge_company(db: Session, keep: Company, drop: Company) -> None:
    db.execute(update(Job).where(Job.company_id == drop.id).values(company_id=keep.id))
    db.execute(update(Source).where(Source.company_id == drop.id).values(company_id=keep.id))
    names = [*(keep.aliases or []), drop.name, *(drop.aliases or [])]
    keep.aliases = list(dict.fromkeys(names))
    db.delete(drop)
    db.flush()


def merge_company_aliases(db: Session, same_employer: SameEmployer) -> list[tuple[str, str]]:
    """Returns (merged name, kept name) pairs. Larger employers are kept."""
    merged = []
    for source in db.scalars(select(Source)):
        companies = source_companies(db, source, limit=50)
        kept: list[Company] = []
        for c in companies:
            if kept and (same := same_employer(c.name, [k.name for k in kept[:8]])):
                target = next(k for k in kept if k.name == same)
                merge_company(db, target, c)
                merged.append((c.name, target.name))
            else:
                kept.append(c)
    return merged


def forget_incomplete(db: Session, prompt_version: str) -> int:
    """Links extracted by an older prompt whose job lacks cities or a graduating class:
    clear their hash so the next crawl extracts them again (now with the list entry, which
    often holds what the detail page leaves out). Returns the number of links."""
    incomplete = select(Job.id).where(
        or_(func.cardinality(Job.cities) == 0, Job.cities.is_(None), Job.grad_years.is_(None))
    )
    res = db.execute(
        update(JobSource)
        .where(
            JobSource.job_id.in_(incomplete),
            or_(JobSource.prompt_version.is_(None), JobSource.prompt_version != prompt_version),
        )
        .values(text_hash=None)
    )
    db.flush()
    return res.rowcount


def counts(db: Session) -> dict[str, int]:
    multi = (
        select(JobSource.job_id)
        .group_by(JobSource.job_id, JobSource.source_id)
        .having(func.count() > 1)
        .subquery()
    )
    return {
        "companies": db.scalar(select(func.count()).select_from(Company)) or 0,
        "jobs": db.scalar(select(func.count()).select_from(Job)) or 0,
        "same_source_merges": db.scalar(select(func.count()).select_from(multi)) or 0,
    }
