from fastapi import APIRouter

from jobget.api.deps import Db
from jobget.api.schemas import RefreshIn, SmsSendIn, SmsSendOut, SmsVerifyIn, TokensOut, UserOut
from jobget.core.config import get_settings
from jobget.core.sms import CodeStore, get_redis, get_sender
from jobget.domain import auth

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/sms/send", response_model=SmsSendOut)
def sms_send(body: SmsSendIn) -> SmsSendOut:
    s = get_settings()
    code = CodeStore(get_redis()).issue(body.phone, get_sender())
    return SmsSendOut(resend_after=s.sms_resend_seconds, dev_code=code if s.is_dev else None)


@router.post("/sms/verify", response_model=TokensOut)
def sms_verify(body: SmsVerifyIn, db: Db) -> TokensOut:
    CodeStore(get_redis()).verify(body.phone, body.code)
    user = auth.get_or_create_user(db, body.phone, body.agree_terms)
    tokens = auth.issue_tokens(db, user)
    return TokensOut(**tokens, user=UserOut.model_validate(user))  # type: ignore[arg-type]


@router.post("/refresh", response_model=TokensOut)
def refresh(body: RefreshIn, db: Db) -> TokensOut:
    user, tokens = auth.rotate(db, body.refresh_token)
    return TokensOut(**tokens, user=UserOut.model_validate(user))  # type: ignore[arg-type]


@router.post("/logout", status_code=204)
def logout(body: RefreshIn, db: Db) -> None:
    auth.logout(db, body.refresh_token)
