"""Plan limits and the server-side VIP check (develop.md §11, req PAY-3/PAY-4)."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from jobget.core.config import get_settings
from jobget.core.errors import ApiError
from jobget.domain.models import UsageCounter, User

Period = Literal["month", "day", "total"]


@dataclass(frozen=True)
class FeatureLimit:
    period: Period
    free: int | None  # None = unlimited
    vip: int | None


@lru_cache
def load_limits(path: Path | None = None) -> dict[str, FeatureLimit]:
    raw = yaml.safe_load((path or get_settings().limits_file).read_text(encoding="utf-8"))
    return {
        name: FeatureLimit(period=spec["period"], free=spec.get("free"), vip=spec.get("vip"))
        for name, spec in raw["features"].items()
    }


def is_vip(user: User, at: datetime | None = None) -> bool:
    at = at or datetime.now(UTC)
    return user.plan == "vip" and user.vip_until is not None and user.vip_until > at


def period_key(period: Period, at: datetime) -> str:
    match period:
        case "month":
            return at.strftime("%Y-%m")
        case "day":
            return at.strftime("%Y-%m-%d")
        case "total":
            return "total"


def _limit_for(user: User, feature: str, at: datetime) -> tuple[FeatureLimit, int | None]:
    limits = load_limits()
    if feature not in limits:
        raise KeyError(f"unknown feature {feature!r}; add it to limits.yaml")
    fl = limits[feature]
    return fl, (fl.vip if is_vip(user, at) else fl.free)


def get_used(db: Session, user_id: uuid.UUID, feature: str, period: str) -> int:
    used = db.scalar(
        select(UsageCounter.used).where(
            UsageCounter.user_id == user_id,
            UsageCounter.feature == feature,
            UsageCounter.period == period,
        )
    )
    return used or 0


def require_feature(db: Session, user: User, feature: str, at: datetime | None = None) -> None:
    """Raise VIP_REQUIRED if the user has no uses left. Call before the expensive work."""
    at = at or datetime.now(UTC)
    fl, limit = _limit_for(user, feature, at)
    if limit is None:
        return
    used = get_used(db, user.id, feature, period_key(fl.period, at))
    if used >= limit:
        raise ApiError(
            402, "VIP_REQUIRED", f"Free limit reached for {feature}", limit=limit, used=used
        )


def record_use(db: Session, user: User, feature: str, at: datetime | None = None) -> None:
    """Count one use. Call only after the feature succeeded (develop.md §9)."""
    at = at or datetime.now(UTC)
    fl, _ = _limit_for(user, feature, at)
    stmt = insert(UsageCounter).values(
        user_id=user.id, feature=feature, period=period_key(fl.period, at), used=1
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["user_id", "feature", "period"],
        set_={"used": UsageCounter.used + 1},
    )
    db.execute(stmt)


def usage_summary(db: Session, user: User, at: datetime | None = None) -> list[dict[str, object]]:
    """For GET /me/usage (PAY-4): "2 of 3 rewrites left this month"."""
    at = at or datetime.now(UTC)
    out: list[dict[str, object]] = []
    for name in load_limits():
        fl, limit = _limit_for(user, name, at)
        used = get_used(db, user.id, name, period_key(fl.period, at))
        out.append({"feature": name, "period": fl.period, "limit": limit, "used": used})
    return out
