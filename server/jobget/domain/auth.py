"""Login sessions: refresh-token issue, rotation and revocation (ACC-1, ACC-4, ACC-5)."""

import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from jobget.core.config import get_settings
from jobget.core.errors import ApiError
from jobget.core.security import create_access_token, hash_token, new_refresh_token, now
from jobget.domain.models import RefreshToken, User


def get_or_create_user(db: Session, phone: str, agree_terms: bool) -> User:
    user = db.scalar(select(User).where(User.phone == phone))
    if user is None:
        if not agree_terms:
            raise ApiError(400, "TERMS_REQUIRED", "Please agree to the Terms and Privacy Policy")
        user = User(phone=phone)
        db.add(user)
    if agree_terms:
        user.terms_version = get_settings().terms_version
        user.terms_agreed_at = now()
    db.flush()
    return user


def issue_tokens(db: Session, user: User, family_id: uuid.UUID | None = None) -> dict[str, object]:
    s = get_settings()
    refresh = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            family_id=family_id or uuid.uuid4(),
            expires_at=now() + timedelta(days=s.refresh_token_days),
        )
    )
    db.flush()
    return {
        "access_token": create_access_token(user.id),
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": s.access_token_minutes * 60,
    }


def _revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now())
    )


def rotate(db: Session, refresh_token: str) -> tuple[User, dict[str, object]]:
    invalid = ApiError(401, "REFRESH_INVALID", "Please log in again")
    row = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(refresh_token))
        .with_for_update()
    )
    if row is None:
        raise invalid
    if row.revoked_at is not None:
        # A spent token came back: it was probably stolen. Kill the whole login.
        _revoke_family(db, row.family_id)
        db.commit()
        raise invalid
    if row.expires_at <= now():
        raise invalid
    user = db.get(User, row.user_id)
    if user is None or user.deleted_at is not None:
        raise invalid
    row.revoked_at = now()
    return user, issue_tokens(db, user, family_id=row.family_id)


def logout(db: Session, refresh_token: str) -> None:
    row = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(refresh_token))
    )
    if row is not None:
        _revoke_family(db, row.family_id)
