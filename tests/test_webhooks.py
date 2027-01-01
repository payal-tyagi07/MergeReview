import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

SECRET = "test-webhook-secret"


@pytest.fixture(autouse=True)
def webhook_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", SECRET)
    get_settings.cache_clear()


def github_signature(raw_body: bytes) -> str:
    digest = hmac.new(SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def test_healthz() -> None:
    with TestClient(app) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_signed_pull_request_returns_200_and_pr_number() -> None:
    raw_body = json.dumps(
        {"action": "opened", "pull_request": {"number": 42}}
    ).encode("utf-8")

    with TestClient(app) as client:
        response = client.post(
            "/webhooks/github",
            content=raw_body,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-Hub-Signature-256": github_signature(raw_body),
                "Content-Type": "application/json",
            },
        )

    assert response.status_code == 200
    assert response.json()["pr_number"] == 42


def test_invalid_signature_returns_401() -> None:
    raw_body = json.dumps({"action": "opened", "pull_request": {"number": 42}}).encode("utf-8")

    with TestClient(app) as client:
        response = client.post(
            "/webhooks/github",
            content=raw_body,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-Hub-Signature-256": "sha256=not-the-right-signature",
                "Content-Type": "application/json",
            },
        )

    assert response.status_code == 401


def test_other_github_event_is_logged_and_ignored() -> None:
    raw_body = json.dumps({"zen": "Keep it logically awesome."}).encode("utf-8")

    with TestClient(app) as client:
        response = client.post(
            "/webhooks/github",
            content=raw_body,
            headers={
                "X-GitHub-Event": "ping",
                "X-Hub-Signature-256": github_signature(raw_body),
            },
        )

    assert response.status_code == 200
    assert response.json() == {"received": True}
