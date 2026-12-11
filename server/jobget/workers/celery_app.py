"""Celery: beat enqueues due sources every 10 minutes; one worker task crawls a batch.

celery -A jobget.workers.celery_app worker -B --concurrency 1 -l info
"""

from celery import Celery

from jobget.core.config import get_settings
from jobget.core.db import get_sessionmaker

app = Celery("jobget", broker=get_settings().redis_url)
app.conf.beat_schedule = {
    "enqueue-due-sources": {"task": "jobget.enqueue_due", "schedule": 600.0},
}
app.conf.task_acks_late = True
app.conf.worker_prefetch_multiplier = 1


@app.task(name="jobget.enqueue_due")
def enqueue_due() -> int:
    from jobget.pipeline.runner import due_sources

    with get_sessionmaker()() as db:
        ids = [str(s.id) for s in due_sources(db)]
    for i in range(0, len(ids), 10):
        crawl_sources.delay(ids[i : i + 10])
    return len(ids)


@app.task(name="jobget.crawl_sources")
def crawl_sources(source_ids: list[str]) -> list[dict]:
    from dataclasses import asdict

    from jobget.domain.models import Source
    from jobget.pipeline.runner import crawl_batch

    with get_sessionmaker()() as db:
        sources = [s for i in source_ids if (s := db.get(Source, i)) is not None]
        return [asdict(r) for r in crawl_batch(db, sources)]
