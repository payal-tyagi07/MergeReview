import hashlib
import hmac
import json
import logging
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request, status

from app.config import get_settings

logger = logging.getLogger("mergereview")

app = FastAPI(title="MergeReview")


def verify_github_signature(raw_body: bytes, signature_header: str | None) -> None:
    """Verify a GitHub X-Hub-Signature-256 header using the shared secret."""

    secret = get_settings().github_webhook_secret
    if not secret or signature_header is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")

    if not signature_header.startswith("sha256="):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")

    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(signature_header, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Return service liveness status."""

    return {"status": "ok"}


@app.post("/webhooks/github")
async def github_webhook(
    request: Request,
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
) -> dict[str, Any]:
    """Receive and verify GitHub webhook events."""

    raw_body = await request.body()
    verify_github_signature(raw_body, x_hub_signature_256)

    if x_github_event != "pull_request":
        logger.info("Ignoring GitHub event", extra={"github_event": x_github_event})
        return {"received": True}

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON") from exc

    action = payload.get("action")
    pr_number = payload.get("pull_request", {}).get("number")
    logger.info(
        "Received pull_request webhook",
        extra={"action": action, "pr_number": pr_number},
    )

    return {"received": True, "action": action, "pr_number": pr_number}
