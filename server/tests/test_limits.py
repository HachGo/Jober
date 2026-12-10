from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from jobget.core.errors import ApiError
from jobget.domain.limits import is_vip, record_use, require_feature, usage_summary
from jobget.domain.models import User

DEC = datetime(2026, 12, 10, tzinfo=UTC)


@pytest.fixture
def user(db: Session) -> User:
    u = User(phone="+8613900000000")
    db.add(u)
    db.flush()
    return u


def test_free_user_blocked_after_limit(db: Session, user: User) -> None:
    for _ in range(3):
        require_feature(db, user, "resume_tailor", at=DEC)
        record_use(db, user, "resume_tailor", at=DEC)
    with pytest.raises(ApiError) as e:
        require_feature(db, user, "resume_tailor", at=DEC)
    assert e.value.code == "VIP_REQUIRED"
    assert e.value.extra == {"limit": 3, "used": 3}


def test_monthly_limit_resets_next_month(db: Session, user: User) -> None:
    for _ in range(3):
        record_use(db, user, "resume_tailor", at=DEC)
    require_feature(db, user, "resume_tailor", at=datetime(2027, 1, 1, tzinfo=UTC))


def test_vip_is_unlimited_until_expiry(db: Session, user: User) -> None:
    user.plan, user.vip_until = "vip", DEC + timedelta(days=5)
    for _ in range(5):
        record_use(db, user, "resume_tailor", at=DEC)
    require_feature(db, user, "resume_tailor", at=DEC)
    # Same month, VIP lapsed: back to the free limit, and 5 uses are already spent.
    later = DEC + timedelta(days=6)
    assert not is_vip(user, at=later)
    with pytest.raises(ApiError):
        require_feature(db, user, "resume_tailor", at=later)


def test_usage_summary(db: Session, user: User) -> None:
    record_use(db, user, "resume_tailor", at=DEC)
    rows = {r["feature"]: r for r in usage_summary(db, user, at=DEC)}
    assert rows["resume_tailor"] == {
        "feature": "resume_tailor",
        "period": "month",
        "limit": 3,
        "used": 1,
    }


def test_unknown_feature_is_a_bug(db: Session, user: User) -> None:
    with pytest.raises(KeyError):
        require_feature(db, user, "teleport", at=DEC)
