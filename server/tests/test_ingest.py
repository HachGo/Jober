"""Database half of the crawl pipeline: change check, dedup, close detection, bookkeeping."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from jobget.crawl.harness import SiteRun
from jobget.domain.models import Company, Job, JobSource, Source
from jobget.pipeline.ingest import CrawlReport, PageResult, finish_source, store_pages

T0 = datetime(2026, 12, 1, tzinfo=UTC)


def ext(title="后端开发工程师", company="示例科技有限公司", cities=("上海",), **kw):
    base = {
        "company": company,
        "title": title,
        "job_type": "fulltime",
        "cities": list(cities),
        "degree": "bachelor",
        "grad_years": [2027, 2027],
        "deadline": "2027-01-31",
        "description": "负责后端服务开发",
        "requirements": ["本科及以上学历"],
        "apply_url": "https://x.com/apply",
        "salary": None,
        "confidence": 0.9,
    }
    return base | kw


def crawl(db, source, pages, when=T0):
    rep = CrawlReport(str(source.id))
    store_pages(db, source, pages, when, rep)
    db.commit()
    return rep


def make_source(db, url="https://x.com/campus"):
    s = Source(url=url)
    db.add(s)
    db.commit()
    return s


def test_new_then_unchanged_then_edited(db) -> None:
    src = make_source(db)
    r1 = crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext())])
    assert (r1.new_jobs, r1.unchanged) == (1, 0)
    job = db.scalar(select(Job))
    assert job.grad_years.lower == 2027 and job.requirements == "本科及以上学历"

    r2 = crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext())], T0 + timedelta(days=1))
    assert (r2.new_jobs, r2.unchanged) == (0, 1)

    edited = ext(deadline="2027-02-28")
    r3 = crawl(db, src, [PageResult("https://x.com/j/1", "h2", edited)], T0 + timedelta(days=2))
    assert (r3.new_jobs, r3.updated) == (0, 1)
    assert db.scalar(select(Job)).deadline.isoformat() == "2027-02-28"
    assert len(db.scalars(select(JobSource)).all()) == 1  # the edit replaced the old link


def test_same_job_from_two_sources_is_one_job(db) -> None:
    a, b = make_source(db), make_source(db, "https://school.edu/jobs")
    crawl(db, a, [PageResult("https://x.com/j/1", "h1", ext())])
    rep = crawl(db, b, [PageResult("https://school.edu/p/9", "h9", ext(company="示例科技"))])
    assert rep.updated == 1 and rep.new_jobs == 0
    assert len(db.scalars(select(Job)).all()) == 1
    assert len(db.scalars(select(JobSource)).all()) == 2
    assert len(db.scalars(select(Company)).all()) == 1  # "示例科技" matched the company


def test_different_city_or_type_is_a_different_job(db) -> None:
    src = make_source(db)
    crawl(
        db,
        src,
        [
            PageResult("https://x.com/j/1", "h1", ext()),
            PageResult("https://x.com/j/2", "h2", ext(cities=["北京"])),
            PageResult("https://x.com/j/3", "h3", ext(job_type="intern")),
        ],
    )
    assert len(db.scalars(select(Job)).all()) == 3


def test_job_closes_after_missing_twice_from_every_source(db) -> None:
    src = make_source(db)
    keep = PageResult("https://x.com/j/1", "h1", ext())
    gone = PageResult("https://x.com/j/2", "h2", ext(title="算法工程师"))
    crawl(db, src, [keep, gone])
    r2 = crawl(db, src, [keep], T0 + timedelta(days=1))
    assert r2.closed == 0  # missed once
    r3 = crawl(db, src, [keep], T0 + timedelta(days=2))
    assert r3.closed == 1
    closed = db.scalar(select(Job).where(Job.title == "算法工程师"))
    assert closed.is_open is False


def test_validation_rejects_and_cleans(db) -> None:
    src = make_source(db)
    rep = crawl(
        db,
        src,
        [
            PageResult("https://x.com/j/1", "h1", ext(confidence=0.2)),
            PageResult("https://x.com/j/2", "h2", None),
            PageResult("https://x.com/j/3", "h3", ext(deadline="2024-01-01", apply_url="x")),
        ],
    )
    assert rep.rejected == 2 and rep.new_jobs == 1
    job = db.scalar(select(Job))
    assert job.deadline is None and job.apply_url is None


def test_source_bookkeeping(db) -> None:
    src = make_source(db)
    failed = SiteRun(seed=src.url, status="failed", summary="no list found")
    for _ in range(4):
        assert finish_source(db, src, failed, None, T0) == "active"
    assert finish_source(db, src, failed, None, T0) == "broken"
    ok = SiteRun(seed=src.url, status="ok", found=["https://x.com/j/1"], listed=12)
    assert finish_source(db, src, ok, None, T0) == "active"
    assert (src.fail_count, src.last_count) == (0, 12)
    blocked = SiteRun(seed=src.url, status="blocked", summary="bot wall")
    assert finish_source(db, src, blocked, None, T0) == "blocked"


def test_edited_posting_keeps_its_job_even_if_title_reads_differently(db) -> None:
    src = make_source(db)
    crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext(title="综合创意写作"))])
    later = ext(title="【2027校招】综合创意写作")
    rep = crawl(db, src, [PageResult("https://x.com/j/1", "h2", later)], T0 + timedelta(days=1))
    assert (rep.new_jobs, rep.updated) == (0, 1)
    assert len(db.scalars(select(Job)).all()) == 1


def test_campaign_tags_do_not_split_jobs_across_sources() -> None:
    from jobget.pipeline.ingest import norm_title

    same = {
        norm_title(t)
        for t in ["【2027校招】综合创意写作", "综合创意写作", "急 27届秋招-综合创意写作"]
    }
    assert len(same) == 1
    assert norm_title("Golang研发工程师") != norm_title("C++研发工程师")


def test_due_sources_respect_interval_and_status(db) -> None:
    from jobget.pipeline.runner import due_sources

    fresh = Source(url="https://a.com", last_crawled_at=T0, interval_min=1440)
    stale = Source(url="https://b.com", last_crawled_at=T0 - timedelta(days=2))
    never = Source(url="https://c.com")
    broken = Source(url="https://d.com", status="broken")
    db.add_all([fresh, stale, never, broken])
    db.commit()
    due = {s.url for s in due_sources(db, T0 + timedelta(hours=1))}
    assert due == {"https://b.com", "https://c.com"}


def test_beat_enqueues_due_sources_in_batches(db, monkeypatch) -> None:
    from jobget.workers import celery_app

    for i in range(12):
        db.add(Source(url=f"https://s{i}.com"))
    db.commit()
    sent: list[list[str]] = []
    monkeypatch.setattr(celery_app.crawl_sources, "delay", lambda ids: sent.append(ids))
    assert celery_app.enqueue_due() == 12
    assert [len(b) for b in sent] == [10, 2]


def test_import_seeds_is_idempotent(db) -> None:
    from jobget.pipeline.runner import import_seeds

    import_seeds(db, ["https://a.com", "https://b.com"])
    import_seeds(db, ["https://a.com"])
    assert len(db.scalars(select(Source)).all()) == 2


def test_import_brings_a_learned_recipe(db) -> None:
    from jobget.crawl.recipe import MemoryRecipes, Recipe
    from jobget.pipeline.runner import import_seeds

    rec = Recipe("https://r.com", "https://r.com/jobs", r"^https://r\.com/j/\d+$", "a.j", "link", 4)
    (src,) = import_seeds(db, ["https://r.com"], recipes=MemoryRecipes(rec))
    assert src.recipe["list_url"] == "https://r.com/jobs"
    assert Recipe(**src.recipe) == rec  # the stored recipe loads back unchanged


def test_capped_crawl_never_counts_unreached_jobs_as_missing(db) -> None:
    src = make_source(db)
    crawl(
        db,
        src,
        [
            PageResult("https://x.com/j/1", "h1", ext()),
            PageResult("https://x.com/j/2", "h2", ext(title="算法工程师")),
        ],
    )
    for day in (1, 2, 3):  # the cap reached only job 1 (new jobs pushed job 2 down)
        rep = CrawlReport(str(src.id))
        store_pages(
            db,
            src,
            [PageResult("https://x.com/j/1", "h1", ext())],
            T0 + timedelta(days=day),
            rep,
            complete=False,
        )
        db.commit()
        assert rep.closed == 0
    assert all(j.is_open for j in db.scalars(select(Job)))


def test_listed_job_whose_page_failed_stays_open(db) -> None:
    src = make_source(db)
    crawl(
        db,
        src,
        [
            PageResult("https://x.com/j/1", "h1", ext()),
            PageResult("https://x.com/j/2", "h2", ext(title="算法工程师")),
        ],
    )
    for day in (1, 2, 3):  # job 2 is still on the list, but its page timed out each time
        rep = CrawlReport(str(src.id))
        store_pages(
            db,
            src,
            [PageResult("https://x.com/j/1", "h1", ext())],
            T0 + timedelta(days=day),
            rep,
            still_listed=["https://x.com/j/2"],
        )
        db.commit()
        assert rep.closed == 0
    assert all(j.is_open for j in db.scalars(select(Job)))


def test_two_urls_with_one_title_on_one_site_are_two_jobs(db) -> None:
    src = make_source(db)
    r = crawl(
        db,
        src,
        [
            PageResult("https://x.com/j/1", "h1", ext(title="招聘实习生")),
            PageResult("https://x.com/j/2", "h2", ext(title="招聘实习生")),
        ],
    )
    assert r.new_jobs == 2 and len(db.scalars(select(Job)).all()) == 2


def test_new_company_name_checked_against_the_sites_employers(db) -> None:
    src = make_source(db)
    crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext(company="哔哩哔哩"))])
    asked: list[tuple[str, list[str]]] = []

    def judge(name: str, known: list[str]) -> str | None:
        asked.append((name, known))
        return "哔哩哔哩" if name == "bilibili" else None

    for i, name in enumerate(["bilibili", "bilibili", "上海宽娱数码科技有限公司"], start=2):
        rep = CrawlReport(str(src.id))
        page = PageResult(f"https://x.com/j/{i}", f"h{i}", ext(company=name, title=f"岗{i}"))
        store_pages(db, src, [page], T0, rep, same_employer=judge)
        db.commit()
    names = sorted(c.name for c in db.scalars(select(Company)))
    assert names == [
        "上海宽娱数码科技有限公司",
        "哔哩哔哩",
    ]  # the model said no to the legal entity
    bili = db.scalar(select(Company).where(Company.name == "哔哩哔哩"))
    assert "bilibili" in bili.aliases
    assert [a[0] for a in asked] == ["bilibili", "上海宽娱数码科技有限公司"]  # asked once per name


def test_page_matching_a_stored_one_apart_from_furniture_is_unchanged(db) -> None:
    src = make_source(db)
    crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext(), text="v1")])
    page = PageResult("https://x.com/j/1", "h2", ext(), True, text="v2", known_hash="h1")
    r = crawl(db, src, [page], T0 + timedelta(days=1))
    assert (r.unchanged, r.updated, r.new_jobs) == (1, 0, 0)
    link = db.scalar(select(JobSource))
    assert (link.text_hash, link.page_text) == ("h2", "v2")  # next time it matches directly


def test_failing_source_waits_longer_each_time(db) -> None:
    from jobget.pipeline.runner import due_sources

    ok = Source(url="https://a.com", last_crawled_at=T0 - timedelta(days=1, hours=1))
    failing = Source(url="https://b.com", last_crawled_at=T0 - timedelta(days=3), fail_count=2)
    db.add_all([ok, failing])
    db.commit()
    assert {s.url for s in due_sources(db, T0)} == {"https://a.com"}  # 2 fails: 4 days
    assert {s.url for s in due_sources(db, T0 + timedelta(days=1, hours=1))} >= {"https://b.com"}


def test_repair_splits_same_source_merges_and_merges_aliases(db) -> None:
    from jobget.pipeline.repair import counts, merge_company_aliases, split_same_source_merges

    src = make_source(db)
    crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext(company="哔哩哔哩"))])
    crawl(db, src, [PageResult("https://x.com/j/3", "h3", ext(company="bilibili", title="岗3"))])
    job = db.scalar(select(Job).where(Job.title == "后端开发工程师"))
    # what an earlier rule did: a second URL of the same site linked to the same job
    db.add(
        JobSource(
            job_id=job.id,
            source_id=src.id,
            raw_url="https://x.com/j/2",
            text_hash="h2",
            extracted=ext(title="招聘实习生"),
            fetched_at=T0,
        )
    )
    db.commit()
    assert counts(db)["same_source_merges"] == 1

    assert split_same_source_merges(db) == 1
    db.commit()
    titles = sorted(j.title for j in db.scalars(select(Job)))
    assert titles == ["后端开发工程师", "岗3", "招聘实习生"]
    assert counts(db)["same_source_merges"] == 0

    merged = merge_company_aliases(db, lambda n, known: "哔哩哔哩" if n == "bilibili" else None)
    db.commit()
    assert [m[0] for m in merged] == ["bilibili"]
    bili = db.scalar(select(Company))
    assert counts(db)["companies"] == 1 and "bilibili" in bili.aliases
    assert {j.company_id for j in db.scalars(select(Job))} == {bili.id}


def test_rejected_page_is_remembered_until_it_becomes_a_posting(db) -> None:
    from jobget.domain.models import RejectedPage

    src = make_source(db)
    url = "https://x.com/n/1"
    r1 = crawl(db, src, [PageResult(url, "h1", ext(confidence=0.2), text="通知 v1")])
    row = db.scalar(select(RejectedPage))
    assert r1.rejected == 1 and (row.text_hash, row.page_text) == ("h1", "通知 v1")
    assert row.reason.startswith("low confidence")

    # next crawl: furniture changed, still not a posting (no model call upstream)
    page = PageResult(url, "h2", None, True, text="通知 v2", known_hash="h1")
    r2 = crawl(db, src, [page], T0 + timedelta(days=1))
    db.refresh(row)
    assert r2.rejected == 1 and row.text_hash == "h2" and row.reason.startswith("low confidence")

    r3 = crawl(db, src, [PageResult(url, "h3", ext(), text="职位")], T0 + timedelta(days=2))
    assert r3.new_jobs == 1 and db.scalar(select(RejectedPage)) is None


def test_incomplete_jobs_from_an_older_prompt_are_extracted_again(db) -> None:
    from jobget.pipeline.repair import forget_incomplete

    src = make_source(db)
    crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext(cities=()))])
    crawl(db, src, [PageResult("https://x.com/j/2", "h2", ext(title="岗2"))])
    for link in db.scalars(select(JobSource)):
        link.prompt_version = "extract_detail_v2"
    db.commit()
    assert forget_incomplete(db, "extract_detail_v3") == 1  # only the job without cities
    db.commit()
    # the next crawl sees no stored hash for it: extracted again, same job updated
    r = crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext(cities=("深圳",)))])
    assert (r.updated, r.new_jobs) == (1, 0)
    assert db.scalar(select(Job).where(Job.title == "后端开发工程师")).cities == ["深圳"]


def test_crawl_stops_asking_a_site_that_stopped_answering(db, monkeypatch) -> None:
    from types import SimpleNamespace

    import jobget.pipeline.ingest as ingest
    from jobget.crawl.tools import Inspection, Toolbox

    src = make_source(db)
    crawl(db, src, [PageResult("https://x.com/j/1", "h1", ext())])
    urls = [f"https://x.com/j/{i}" for i in range(1, 7)]
    run = SiteRun(seed=src.url, status="ok", found=urls, listed=6, complete=True)
    monkeypatch.setattr(ingest, "run_site", lambda *a, **k: run)
    asked: list[str] = []

    def down(self, url):
        asked.append(url)
        return Inspection(url, False, None, "", "", error="unreachable: Page.goto: Timeout")

    monkeypatch.setattr(Toolbox, "inspect", down)
    llm = SimpleNamespace(json=lambda *a: None)
    rep = ingest.crawl_source(db, src, None, SimpleNamespace(), llm, cap=30)
    assert len(asked) == 3 and rep.rejected == 6
    assert any("stopped answering" in n for n in rep.notes)
    assert db.scalar(select(JobSource)).missed == 0  # still listed: never counted as missing
