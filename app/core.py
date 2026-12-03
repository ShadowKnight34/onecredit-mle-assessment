"""Validation and embedding helpers for the OneCredit company feed."""
import json
from datetime import datetime, timezone
from typing import Any


class InvalidEvent(ValueError):
    """A malformed upstream event that should not be retried indefinitely."""


def parse_event(payload: bytes) -> dict[str, Any]:
    try:
        event = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidEvent(f"invalid JSON: {exc}") from exc
    if not isinstance(event, dict):
        raise InvalidEvent("event must be an object")
    kind = event.get("type")
    if kind not in ("company-upserted", "company-struck-off"):
        raise InvalidEvent("unknown event type")
    reg = event.get("registrationNumber")
    if not isinstance(reg, str) or not reg.strip():
        raise InvalidEvent("missing/invalid registrationNumber")
    value = event.get("updatedAt")
    if not isinstance(value, str):
        raise InvalidEvent("updatedAt must be an ISO timestamp string")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            raise ValueError("timezone required")
    except ValueError as exc:
        raise InvalidEvent("invalid updatedAt") from exc
    data = event.get("data", {})
    if kind == "company-upserted" and not isinstance(data, dict):
        raise InvalidEvent("upsert data must be an object")
    if not isinstance(data, dict):
        data = {}
    result = {"type": kind, "registrationNumber": reg.strip(),
              "updatedAt": dt.astimezone(timezone.utc), "data": {}}
    for key in ("companyName", "natureOfBusiness", "industry", "state"):
        item = data.get(key)
        # Missing/null values are unknown; preserve prior values on partial updates.
        # Empty descriptions are retained, but not embedded.
        if item is not None and not isinstance(item, str):
            raise InvalidEvent(f"{key} must be a string or null")
        result["data"][key] = item.strip() if isinstance(item, str) else None
    return result
