import json
from datetime import timezone

import pytest
from app.core import InvalidEvent, parse_event


def event(**overrides):
    obj = {"type": "company-upserted", "registrationNumber": "SYN-000001",
           "updatedAt": "2026-08-14T09:00:00+08:00",
           "data": {"companyName": "A", "natureOfBusiness": "Cafes"}}
    obj.update(overrides)
    return json.dumps(obj).encode()


def test_valid_event():
    result = parse_event(event())
    assert result["updatedAt"].tzinfo == timezone.utc
    assert result["data"]["natureOfBusiness"] == "Cafes"


@pytest.mark.parametrize("payload", [b"null", b"{broken", b"[]", event(registrationNumber=123),
                                       event(updatedAt=100), event(data="bad")])
def test_invalid_events(payload):
    with pytest.raises(InvalidEvent):
        parse_event(payload)


def test_struck_off():
    result = parse_event(event(type="company-struck-off", data=None))
    assert result["type"] == "company-struck-off"


def test_missing_description_is_allowed():
    result = parse_event(event(data={"companyName": "Only Name"}))
    assert result["data"]["natureOfBusiness"] is None


def test_utc_normalization():
    result = parse_event(event(updatedAt="2026-08-14T09:00:00+08:00"))
    assert result["updatedAt"].isoformat() == "2026-08-14T01:00:00+00:00"


def test_partial_update_normalizes_fields():
    result = parse_event(event(data={"companyName": "  Example  ", "state": None}))
    assert result["data"] == {"companyName": "Example", "natureOfBusiness": None,
                              "industry": None, "state": None}


@pytest.mark.parametrize("field", ["companyName", "natureOfBusiness", "industry", "state"])
def test_bad_field_type_rejected(field):
    with pytest.raises(InvalidEvent):
        parse_event(event(data={field: 10}))


def test_naive_timestamp_rejected():
    with pytest.raises(InvalidEvent):
        parse_event(event(updatedAt="2026-08-14T09:00:00"))
