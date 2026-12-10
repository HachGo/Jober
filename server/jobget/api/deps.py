from typing import Annotated

import jwt
from fastapi import Depends, Header
from sqlalchemy.orm import Session

from jobget.core.db import get_db
from jobget.core.errors import ApiError
from jobget.core.security import decode_access_token
from jobget.domain.models import User

Db = Annotated[Session, Depends(get_db)]


def current_user(db: Db, authorization: Annotated[str | None, Header()] = None) -> User:
    unauthorized = ApiError(401, "UNAUTHORIZED", "Please log in")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise unauthorized
    try:
        user_id = decode_access_token(authorization[7:].strip())
    except (jwt.PyJWTError, ValueError, KeyError):
        raise unauthorized from None
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(current_user)]
