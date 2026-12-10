"""SMS login codes (ACC-1). Codes live in Redis with a TTL; only a hash is stored."""

import logging
from functools import lru_cache
from typing import Protocol

import redis

from jobget.core.config import get_settings
from jobget.core.errors import ApiError
from jobget.core.security import hash_token, new_sms_code

log = logging.getLogger(__name__)


class SmsSender(Protocol):
    def send_code(self, phone: str, code: str) -> None: ...


class ConsoleSender:
    """Local dev only: prints the code instead of sending it."""

    def send_code(self, phone: str, code: str) -> None:
        log.warning("DEV SMS code for %s: %s", phone, code)


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, decode_responses=True)


@lru_cache
def get_sender() -> SmsSender:
    provider = get_settings().sms_provider
    if provider == "console":
        return ConsoleSender()
    raise RuntimeError(f"SMS provider {provider!r} is not implemented yet")


class CodeStore:
    def __init__(self, r: redis.Redis) -> None:
        self.r = r
        self.s = get_settings()

    def issue(self, phone: str, sender: SmsSender) -> str:
        """Create, store and send a code. Returns it (the caller only exposes it in dev)."""
        # Resend cooldown: atomic SET NX so two fast clicks can't both send.
        if not self.r.set(f"sms:cooldown:{phone}", "1", nx=True, ex=self.s.sms_resend_seconds):
            raise ApiError(
                429,
                "SMS_TOO_SOON",
                "Please wait before requesting another code",
                retry_after=self.r.ttl(f"sms:cooldown:{phone}"),
            )
        daily_key = f"sms:daily:{phone}"
        sent_today = self.r.incr(daily_key)
        if sent_today == 1:
            self.r.expire(daily_key, 86400)
        if sent_today > self.s.sms_max_per_phone_per_day:
            raise ApiError(429, "SMS_DAILY_LIMIT", "Too many codes today; try again tomorrow")

        code = new_sms_code()
        pipe = self.r.pipeline()
        pipe.set(f"sms:code:{phone}", hash_token(code), ex=self.s.sms_code_ttl_seconds)
        pipe.delete(f"sms:attempts:{phone}")
        pipe.execute()
        sender.send_code(phone, code)
        return code

    def verify(self, phone: str, code: str) -> None:
        """Raise unless the code is right. A code works once."""
        attempts_key = f"sms:attempts:{phone}"
        attempts = self.r.incr(attempts_key)
        self.r.expire(attempts_key, self.s.sms_code_ttl_seconds)
        if attempts > self.s.sms_max_verify_attempts:
            self.r.delete(f"sms:code:{phone}")
            raise ApiError(429, "SMS_TOO_MANY_ATTEMPTS", "Too many tries; request a new code")
        code_key = f"sms:code:{phone}"
        stored = self.r.get(code_key)
        if stored is None or stored != hash_token(code):
            raise ApiError(400, "SMS_CODE_INVALID", "Code is wrong or expired")
        # Consume it: GETDEL means only one of two concurrent correct requests wins.
        if self.r.getdel(code_key) != stored:
            raise ApiError(400, "SMS_CODE_INVALID", "Code is wrong or expired")
        self.r.delete(attempts_key)
