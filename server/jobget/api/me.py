from fastapi import APIRouter

from jobget.api.deps import CurrentUser, Db
from jobget.api.schemas import UsageOut, UserOut
from jobget.domain.limits import usage_summary

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.delete("", status_code=204)
def delete_me(user: CurrentUser, db: Db) -> None:
    """ACC-6: hard delete. Personal rows cascade; orders keep an anonymous record."""
    db.delete(user)


@router.get("/usage", response_model=list[UsageOut])
def usage(user: CurrentUser, db: Db) -> list[UsageOut]:
    return [UsageOut.model_validate(u) for u in usage_summary(db, user)]
