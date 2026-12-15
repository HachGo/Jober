from fastapi.testclient import TestClient

from jobget.core.config import Settings


def _preflight(client: TestClient, origin: str) -> str | None:
    r = client.options("/v1/me", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
    return r.headers.get("access-control-allow-origin")


def test_desktop_webview_origin_may_call_the_api(client: TestClient) -> None:
    assert _preflight(client, "http://tauri.localhost") == "http://tauri.localhost"
    assert _preflight(client, "https://evil.example.com") is None


def test_cors_origins_come_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("JOBGET_CORS_ORIGINS", '["https://app.example.com"]')
    s = Settings(env="prod", jwt_secret="x" * 40, sms_provider="aliyun")
    assert s.allowed_origins == ["https://app.example.com"]


def test_vite_dev_server_is_allowed_only_in_local_dev() -> None:
    assert "http://localhost:1420" in Settings(env="local").allowed_origins
    prod = Settings(env="prod", jwt_secret="x" * 40, sms_provider="aliyun")
    assert "http://localhost:1420" not in prod.allowed_origins
