"""Checks the supplied synthetic feed without requiring external services."""
from collections import Counter
from pathlib import Path

from app.core import InvalidEvent, parse_event

FEED = Path(__file__).resolve().parents[1] / "data" / "feed.jsonl"


def test_feed_parses_and_reports_malformed_messages():
    counts = Counter()
    companies = set()
    for payload in FEED.read_bytes().splitlines():
        counts["total"] += 1
        try:
            event = parse_event(payload)
        except InvalidEvent:
            counts["malformed"] += 1
            continue
        counts[event["type"]] += 1
        companies.add(event["registrationNumber"])
    assert counts == {"total": 2518, "malformed": 76,
                      "company-upserted": 2434, "company-struck-off": 8}
    # Valid company events are not accidentally rejected by validation.
    assert len(companies) > 1800
