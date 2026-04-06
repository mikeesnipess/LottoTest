from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


def post_slack_incoming_webhook(webhook_url: str, payload: dict[str, Any], *, timeout: int = 30) -> str:
    """
    POST JSON to Slack Incoming Webhook. Returns response body (often 'ok').
    """
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        raise RuntimeError(f"Slack webhook HTTP {e.code}: {body}") from e
