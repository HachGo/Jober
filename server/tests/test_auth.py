from fastapi.testclient import TestClient

PHONE = "138 0013 8000"


def _login(client: TestClient, phone: str = PHONE, agree: bool = True) -> dict:
    sent = client.post("/v1/auth/sms/send", json={"phone": phone})
    assert sent.status_code == 200, sent.text
    code = sent.json()["dev_code"]
    r = client.post(
        "/v1/auth/sms/verify", json={"phone": phone, "code": code, "agree_terms": agree}
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_login_creates_user_and_me_works(client: TestClient) -> None:
    out = _login(client)
    assert out["user"]["phone"] == "+8613800138000"
    me = client.get("/v1/me", headers={"Authorization": f"Bearer {out['access_token']}"})
    assert me.status_code == 200
    assert me.json()["plan"] == "free"


def test_invalid_phone_rejected(client: TestClient) -> None:
    assert client.post("/v1/auth/sms/send", json={"phone": "12345"}).status_code == 422


def test_new_user_must_agree_terms(client: TestClient) -> None:
    code = client.post("/v1/auth/sms/send", json={"phone": PHONE}).json()["dev_code"]
    r = client.post("/v1/auth/sms/verify", json={"phone": PHONE, "code": code})
    assert r.status_code == 400
    assert r.json()["code"] == "TERMS_REQUIRED"


def test_resend_cooldown(client: TestClient) -> None:
    client.post("/v1/auth/sms/send", json={"phone": PHONE})
    r = client.post("/v1/auth/sms/send", json={"phone": PHONE})
    assert r.status_code == 429
    assert r.json()["code"] == "SMS_TOO_SOON"


def test_code_works_once_and_wrong_code_fails(client: TestClient) -> None:
    code = client.post("/v1/auth/sms/send", json={"phone": PHONE}).json()["dev_code"]
    wrong = "000000" if code != "000000" else "111111"
    body = {"phone": PHONE, "agree_terms": True}
    assert client.post("/v1/auth/sms/verify", json={**body, "code": wrong}).status_code == 400
    assert client.post("/v1/auth/sms/verify", json={**body, "code": code}).status_code == 200
    assert client.post("/v1/auth/sms/verify", json={**body, "code": code}).status_code == 400


def test_too_many_attempts_burns_the_code(client: TestClient) -> None:
    code = client.post("/v1/auth/sms/send", json={"phone": PHONE}).json()["dev_code"]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        client.post("/v1/auth/sms/verify", json={"phone": PHONE, "code": wrong})
    r = client.post("/v1/auth/sms/verify", json={"phone": PHONE, "code": code})
    assert r.json()["code"] == "SMS_TOO_MANY_ATTEMPTS"


def test_refresh_rotates_and_reuse_revokes_family(client: TestClient) -> None:
    first = _login(client)["refresh_token"]
    r1 = client.post("/v1/auth/refresh", json={"refresh_token": first})
    assert r1.status_code == 200
    second = r1.json()["refresh_token"]
    assert second != first
    # Replaying the spent token is treated as theft: it fails and kills the new one too.
    assert client.post("/v1/auth/refresh", json={"refresh_token": first}).status_code == 401
    assert client.post("/v1/auth/refresh", json={"refresh_token": second}).status_code == 401


def test_logout_revokes_refresh(client: TestClient) -> None:
    rt = _login(client)["refresh_token"]
    assert client.post("/v1/auth/logout", json={"refresh_token": rt}).status_code == 204
    assert client.post("/v1/auth/refresh", json={"refresh_token": rt}).status_code == 401


def test_me_requires_token(client: TestClient) -> None:
    assert client.get("/v1/me").status_code == 401
    bad = client.get("/v1/me", headers={"Authorization": "Bearer nope"})
    assert bad.json()["code"] == "UNAUTHORIZED"


def test_delete_account(client: TestClient) -> None:
    out = _login(client)
    h = {"Authorization": f"Bearer {out['access_token']}"}
    assert client.delete("/v1/me", headers=h).status_code == 204
    assert client.get("/v1/me", headers=h).status_code == 401
    rt = {"refresh_token": out["refresh_token"]}
    assert client.post("/v1/auth/refresh", json=rt).status_code == 401
