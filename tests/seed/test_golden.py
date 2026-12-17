"""The hand-written fixtures: the 30 live inbox messages and the golden eval set."""
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

import pytest

from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.spec import DIMENSION_RANGES, check_value
from orderdesk.schema import FIELD_CATEGORY, ITEM_FIELDS, TABS
from orderdesk.seed.catalogue import CATALOGUE_ROWS
from orderdesk.seed.cast import CAST_CUSTOMERS, CAST_ORDERS

ROOT = Path(__file__).resolve().parents[2]
LIVE_KEYS = {"message_id", "received_at", "channel", "sender", "sender_name", "subject", "body", "about"}
CHANNELS = {"email", "whatsapp", "instagram", "phone_note"}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture(scope="module")
def live() -> list[dict]:
    return read_jsonl(ROOT / "data" / "fixtures" / "live_inbox.jsonl")


@pytest.fixture(scope="module")
def cases() -> list[dict]:
    return read_jsonl(ROOT / "data" / "golden" / "cases.jsonl")


@pytest.fixture(scope="module")
def catalogue() -> Catalogue:
    return Catalogue.from_rows(CATALOGUE_ROWS)


def test_live_inbox_shape(live):
    assert len(live) == 30
    for message in live:
        assert set(message) == LIVE_KEYS
        assert message["channel"] in CHANNELS
        assert message["body"].strip() and message["about"].strip()
    times = [m["received_at"] for m in live]
    assert times == sorted(times)


def test_live_inbox_covers_the_demo_cases(live):
    bodies = " ".join(m["body"] for m in live)
    assert "Stiffkey Blue" in bodies
    assert "same taps as last time" in bodies.lower()
    assert re.search(r"\d+\s?cm", bodies) and re.search(r"inch", bodies)
    channels = [m["channel"] for m in live]
    assert all(channels.count(channel) >= 3 for channel in CHANNELS)


def test_live_senders_are_cast_contacts_or_deliberately_unknown(live):
    known = set()
    for customer in CAST_CUSTOMERS:
        known |= {customer["email"], customer["instagram"], _intl(customer["phone"]), _intl(customer["whatsapp"])}
    for message in live:
        if message["sender"] not in known:
            assert "unknown" in message["about"].lower() or "not an order" in message["about"].lower() \
                or "new enquiry" in message["about"].lower() or "partner" in message["about"].lower(), message["message_id"]


def _intl(number: str) -> str:
    digits = re.sub(r"\D", "", number)
    if not digits:
        return ""
    digits = digits[2:] if digits.startswith("44") else digits[1:]
    return f"+44 {digits[:4]} {digits[4:]}"


def test_golden_shape(cases):
    assert 22 <= len(cases) <= 25
    assert len({case["case_id"] for case in cases}) == len(cases)
    for case in cases:
        assert set(case["message"]) == set(TABS["Inbox"])
        assert set(case["before"]) == {"customers", "orders", "items"}
        assert case["expected"]["decision"] in {"existing_order", "new_enquiry", "not_an_order"}
        if case["expected"]["decision"] == "existing_order":
            assert case["expected"]["order_id"] in {o["order_id"] for o in case["before"]["orders"]}
        else:
            assert case["expected"]["order_id"] is None
            assert case["expected"]["fields"] == []


def test_golden_snapshots_are_self_contained(cases):
    cast_ids = {c["customer_id"] for c in CAST_CUSTOMERS} | {o["order_id"] for o in CAST_ORDERS}
    for case in cases:
        before = case["before"]
        customers = {c["customer_id"] for c in before["customers"]}
        orders = {o["order_id"] for o in before["orders"]}
        assert not (customers | orders) & cast_ids
        for customer in before["customers"]:
            assert set(customer) == set(TABS["Customers"])
        for order in before["orders"]:
            assert set(order) == set(TABS["Orders"])
            assert order["customer_id"] in customers
        for item in before["items"]:
            assert set(item) == set(TABS["OrderItems"])
            assert item["order_id"] in orders


def test_golden_expected_values_pass_the_checks(cases, catalogue):
    for case in cases:
        items = {(i["order_id"], i["item_no"]) for i in case["before"]["items"]}
        for expected in case["expected"]["fields"]:
            assert expected["field"] in ITEM_FIELDS
            assert (case["expected"]["order_id"], expected["item_no"]) in items, case["case_id"]
            result = check_value(catalogue, expected["field"], str(expected["value"]))
            assert result.status == "ok", (case["case_id"], expected)
            assert result.value == expected["value"], (case["case_id"], expected)
            if expected["field"] in DIMENSION_RANGES:
                assert isinstance(expected["value"], int)
            else:
                assert expected["field"] in FIELD_CATEGORY


def test_golden_covers_the_hard_cases(cases):
    decisions = [case["expected"]["decision"] for case in cases]
    assert {"existing_order", "new_enquiry", "not_an_order"} <= set(decisions)
    existing_no_fields = [c for c in cases if c["expected"]["decision"] == "existing_order" and not c["expected"]["fields"]]
    assert existing_no_fields, "a question with no decision must expect no fields"
    assert len({case["message"]["channel"] for case in cases}) == 4


def test_golden_is_not_a_copy_of_the_live_inbox(cases, live):
    """Not even a near-copy: the eval must test reading, not memory of the demo."""
    for case in cases:
        for message in live:
            ratio = SequenceMatcher(None, case["message"]["body"], message["body"]).ratio()
            assert ratio < 0.6, (case["case_id"], message["message_id"], round(ratio, 2))
