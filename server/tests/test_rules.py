from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobget.domain.models import Company, Job, Memory, User
from jobget.domain.rules import HardRule, active_hard_rules, compile_rules, parse_rule


def _titles(db: Session, *rules: HardRule) -> set[str]:
    return set(db.scalars(select(Job.title).where(compile_rules(rules))))


@pytest.fixture
def jobs(db: Session) -> None:
    tencent = Company(name="腾讯", aliases=["Tencent"], type="big_tech")
    wb = Company(name="某外包", type="outsourcing")
    db.add_all([tencent, wb])
    db.flush()
    db.add_all(
        [
            Job(title="后端 上海", company_id=tencent.id, cities=["上海"], job_type="fulltime"),
            Job(title="后端 北京", company_id=tencent.id, cities=["北京"], job_type="fulltime"),
            Job(
                title="后端 北京上海",
                company_id=tencent.id,
                cities=["北京", "上海"],
                job_type="intern",
            ),
            Job(title="销售代表", company_id=tencent.id, cities=["杭州"], job_type="fulltime"),
            Job(title="外包开发", company_id=wb.id, cities=["上海"], job_type="fulltime"),
            Job(title="无城市", company_id=None, cities=None, job_type=None),
        ]
    )
    db.flush()


def test_no_rules_returns_everything(db: Session, jobs: None) -> None:
    assert len(_titles(db)) == 6


def test_city_in_requires_a_matching_city_and_excludes_unknown(db: Session, jobs: None) -> None:
    got = _titles(db, HardRule(field="city", op="in", values=["上海", "杭州"]))
    assert got == {"后端 上海", "后端 北京上海", "销售代表", "外包开发"}


def test_city_not_in_hides_only_jobs_entirely_in_excluded_cities(db: Session, jobs: None) -> None:
    # req.md MEM acceptance: "no jobs in Beijing" -> zero Beijing-only jobs.
    got = _titles(db, HardRule(field="city", op="not_in", values=["北京"]))
    assert "后端 北京" not in got
    assert {"后端 北京上海", "无城市"} <= got


def test_company_type_not_in(db: Session, jobs: None) -> None:
    got = _titles(db, HardRule(field="company_type", op="not_in", values=["outsourcing"]))
    assert "外包开发" not in got
    assert "无城市" in got  # unknown company is kept by a "not_in" rule


def test_company_matches_alias(db: Session, jobs: None) -> None:
    got = _titles(db, HardRule(field="company", op="in", values=["Tencent"]))
    assert got == {"后端 上海", "后端 北京", "后端 北京上海", "销售代表"}


def test_job_type_in(db: Session, jobs: None) -> None:
    assert _titles(db, HardRule(field="job_type", values=["intern"])) == {"后端 北京上海"}


def test_keyword_exclude_is_case_insensitive_and_escapes_like(db: Session, jobs: None) -> None:
    assert "销售代表" not in _titles(db, HardRule(field="keyword_exclude", values=["销售"]))
    # "%" must be treated literally, not as a wildcard that hides everything.
    assert len(_titles(db, HardRule(field="keyword_exclude", values=["%"]))) == 6


def test_rules_combine_with_and(db: Session, jobs: None) -> None:
    got = _titles(
        db,
        HardRule(field="city", values=["上海"]),
        HardRule(field="company_type", op="not_in", values=["outsourcing"]),
    )
    assert got == {"后端 上海", "后端 北京上海"}


def test_keyword_exclude_op_is_normalized() -> None:
    assert HardRule(field="keyword_exclude", op="in", values=["x"]).op == "not_in"


def test_parse_rule_rejects_unsupported() -> None:
    assert parse_rule({"field": "salary", "op": "in", "values": ["20k"]}) is None
    assert parse_rule({"field": "city", "op": "in", "values": [" ", ""]}) is None
    assert parse_rule("only shanghai") is None


def test_active_hard_rules_skips_unconfirmed_expired_and_invalid(db: Session) -> None:
    u = User(phone="+8613800000000")
    db.add(u)
    db.flush()
    now = datetime.now(UTC)
    v = {"field": "city", "op": "in", "values": ["上海"]}
    mems = [
        Memory(user_id=u.id, type="hard_rule", text="ok", value=v, source="user", confirmed=True),
        Memory(
            user_id=u.id,
            type="hard_rule",
            text="learned",
            value=v,
            source="inferred",
            confirmed=False,
        ),
        Memory(
            user_id=u.id,
            type="hard_rule",
            text="old",
            value=v,
            source="user",
            confirmed=True,
            expires_at=now - timedelta(days=1),
        ),
        Memory(
            user_id=u.id,
            type="hard_rule",
            text="bad",
            value={"x": 1},
            source="user",
            confirmed=True,
        ),
        Memory(user_id=u.id, type="soft_pref", text="pref", value=v, source="user", confirmed=True),
    ]
    assert len(active_hard_rules(mems, at=now)) == 1
