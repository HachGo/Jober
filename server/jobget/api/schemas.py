import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_CN_MOBILE = re.compile(r"^1[3-9]\d{9}$")


def normalize_phone(v: str) -> str:
    """Accept '13800138000', '+86 138 0013 8000', '86-13800138000'. Store as +86XXXXXXXXXXX."""
    digits = re.sub(r"[\s\-()]", "", v)
    digits = digits.removeprefix("+")
    if digits.startswith("86") and len(digits) == 13:
        digits = digits[2:]
    if not _CN_MOBILE.match(digits):
        raise ValueError("Enter a valid mainland China mobile number")
    return "+86" + digits


class SmsSendIn(BaseModel):
    phone: str

    _n = field_validator("phone")(classmethod(lambda cls, v: normalize_phone(v)))


class SmsSendOut(BaseModel):
    ok: bool = True
    resend_after: int
    dev_code: str | None = None  # only filled in local dev


class SmsVerifyIn(BaseModel):
    phone: str
    code: str = Field(pattern=r"^\d{6}$")
    agree_terms: bool = False

    _n = field_validator("phone")(classmethod(lambda cls, v: normalize_phone(v)))


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    phone: str | None
    plan: str
    vip_until: datetime | None
    locale: str
    created_at: datetime


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    user: UserOut


class UsageOut(BaseModel):
    feature: str
    period: str
    limit: int | None
    used: int
