"""The inbox pipeline: messages in, pending suggestions out, a person approves.

Every test builds a tiny Sheet in a temp workbook and a FakeClient that
answers in place of Claude, so nothing touches the network.
"""

import json

import anthropic
import httpx2 as httpx  # the installed SDK uses httpx2
import pytest

from orderdesk import pipeline
from orderdesk.ai import client
from orderdesk.ai.client import AIError
from orderdesk.ai.schemas import Contact, DraftResult, ExtractResult, FieldFinding, MatchResult, NewItem
from orderdesk.pipeline import (
    ChangedInSheet,
    approve,
    approve_all_safe,
    process_message,
    process_new_messages,
    reject,
    set_status,
    suggest_next_status,
)
from orderdesk.store import LocalStore
from tests.ai.fake_client import FakeClient, make_response

CATALOGUE = [
    {"category": "product", "name": "Vanity Unit", "code": "V12", "price_ex_vat": 1200, "weight_kg": 40, "width_band_max_mm": 1200},
    {"category": "product", "name": "Mirror Cabinet", "code": "M6", "price_ex_vat": 400, "weight_kg": 15, "width_band_max_mm": 900},
    {"category": "paint", "name": "Hague Blue", "code": "P2", "price_ex_vat": 0},
    {"category": "paint", "name": "Chalk White", "code": "P1", "price_ex_vat": 0},
    {"category": "stone", "name": "Carrara Marble", "code": "S1", "price_ex_vat": 300},
    {"category": "basin", "name": "Oval Basin", "code": "B1", "price_ex_vat": 100},
    {"category": "taps", "name": "Mono Mixer", "code": "T1", "price_ex_vat": 80},
    {"category": "waste", "name": "Click Clack", "code": "W1", "price_ex_vat": 20},
]
CUSTOMER = {"customer_id": "C-0001", "name": "Jo Fletcher", "email": "jo@example.com", "phone": "", "whatsapp": "", "instagram": ""}
ORDER = {"order_id": "HM-1001", "customer_id": "C-0001", "created": "2026-12-01", "status": "Spec in progress", "project_name": "Ensuite"}
# Item 1 still needs its width and paint colour; everything else is chosen.
ITEM = {"order_id": "HM-1001", "item_no": 1, "product": "Vanity Unit", "width_mm": None, "depth_mm": 450, "height_mm": 850,
        "paint_colour": "", "stone_top": "Carrara Marble", "basin": "Oval Basin", "taps": "Mono Mixer", "waste": "Click Clack"}
BODY = "Hi, Farrow & Ball Hague Blue please, and make it 60cm wide. Do you do matching mirrors?"


def inbox_row(message_id: str, sender: str = "jo@example.com", channel: str = "email", body: str = BODY,
              received_at: str = "2026-12-16 09:00") -> dict:
    return {"message_id": message_id, "received_at": received_at, "channel": channel, "sender": sender,
            "sender_name": "", "subject": "", "body": body, "processed": "no", "matched_order_id": "", "note": ""}


@pytest.fixture(autouse=True)
def reset_ai_client(monkeypatch):
    """Fixed "today", and put the real Claude client back after each test."""
    monkeypatch.setenv("ORDERDESK_TODAY", "2026-12-16")
    yield
    client.set_client(None)
    client.USAGE.clear()


@pytest.fixture
def store(tmp_path) -> LocalStore:
    store = LocalStore(tmp_path / "sheet.xlsx")
    store.ensure_tabs()
    store.append("Catalogue", CATALOGUE)
    store.append("Customers", [CUSTOMER])
    store.append("Orders", [ORDER])
    store.append("OrderItems", [ITEM])
    store.append("Inbox", [inbox_row("M-00001")])
    return store


def finding(field: str, value: str, quote: str, item_no: int | None = 1, confidence: str = "high",
            new_item_ref: int | None = None) -> FieldFinding:
    return FieldFinding(item_no=item_no, new_item_ref=new_item_ref, field=field, value=value, quote=quote,
                        confidence=confidence, change_of_mind=False)


def extracted(findings: list[FieldFinding] = (), new_items: list[NewItem] = (), questions: list[str] = (),
              contact: Contact | None = None, urgent_reason: str | None = None) -> ExtractResult:
    return ExtractResult(summary="", findings=list(findings), new_items=list(new_items),
                         customer_questions=list(questions), urgent=urgent_reason is not None,
                         urgent_reason=urgent_reason, contact=contact)


def claude_answers(*answers) -> FakeClient:
    """Queue Claude's answers in call order (exceptions are raised instead)."""
    fake = FakeClient(*[answer if isinstance(answer, Exception) else make_response(answer) for answer in answers])
    client.set_client(fake)
    return fake


def draft(body: str = "Hi Jo, which width would you like?") -> DraftResult:
    return DraftResult(body=body)


def rows(store: LocalStore, tab: str, **match) -> list[dict]:
    return [row for row in store.read(tab) if all(row[key] == value for key, value in match.items())]


def one(store: LocalStore, tab: str, **match) -> dict:
    found = rows(store, tab, **match)
    assert len(found) == 1, found
    return found[0]


def item(store: LocalStore, item_no: int = 1) -> dict:
    return one(store, "OrderItems", order_id="HM-1001", item_no=item_no)


# --- Processing a message ------------------------------------------------------

def test_processing_creates_pending_suggestions_with_checks(store):
    claude_answers(extracted([
        finding("paint_colour", "Sage Mist", "Sage Mist please"),  # not in the catalogue, and an invented quote
        finding("width_mm", "60cm", "make it 60cm wide"),
    ]), draft())

    outcome = process_message(store, "M-00001")

    assert outcome.decision == "existing_order" and outcome.order_id == "HM-1001"
    assert outcome.suggestions == 2 and outcome.error is None
    paint = one(store, "Suggestions", field="paint_colour")
    assert paint["type"] == "field_update" and paint["state"] == "pending"
    assert paint["catalogue_check"] == "not_in_catalogue" and "not in the catalogue" in paint["note"]
    assert paint["value"] == "Sage Mist"  # the customer's wording is kept so a person can look at it
    assert paint["quote_ok"] == "no"
    width = one(store, "Suggestions", field="width_mm")
    assert width["catalogue_check"] == "ok" and width["quote_ok"] == "yes"
    assert width["order_id"] == "HM-1001" and width["item_no"] == 1 and width["message_id"] == "M-00001"
    assert width["old_value"] == "" and width["confidence"] == "high"
    inbox = one(store, "Inbox", message_id="M-00001")
    assert inbox["processed"] == "yes" and inbox["matched_order_id"] == "HM-1001"
    assert item(store)["paint_colour"] == ""  # nothing written to the item until a person approves


def test_cm_measurement_converted(store):
    claude_answers(extracted([finding("width_mm", "60cm", "make it 60cm wide")]), draft())
    process_message(store, "M-00001")
    assert one(store, "Suggestions", field="width_mm")["value"] == "600"


def test_html_escaped_quote_is_unescaped_before_checking(store):
    # Claude sees "&" escaped as "&amp;" in the prompt and may quote it that way.
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Farrow &amp; Ball Hague Blue")]), draft())
    process_message(store, "M-00001")
    paint = one(store, "Suggestions", field="paint_colour")
    assert paint["quote"] == "Farrow & Ball Hague Blue" and paint["quote_ok"] == "yes"


def test_catalogue_name_replaces_customer_spelling(store):
    claude_answers(extracted([finding("paint_colour", "hague blue", "Hague Blue please")]), draft())
    process_message(store, "M-00001")
    assert one(store, "Suggestions", field="paint_colour")["value"] == "Hague Blue"


def test_finding_equal_to_current_value_is_skipped(store):
    claude_answers(extracted([finding("depth_mm", "45cm", "60cm wide"), finding("basin", "oval basin", "60cm wide")]), draft())
    outcome = process_message(store, "M-00001")
    assert outcome.suggestions == 0
    assert rows(store, "Suggestions") == []


def test_already_processed_message_is_left_alone(store):
    store.update("Inbox", {"message_id": "M-00001"}, {"processed": "yes"})
    fake = claude_answers()
    outcome = process_message(store, "M-00001")
    assert outcome.error == "Already processed"
    assert fake.calls == [] and rows(store, "Suggestions") == []


def test_not_an_order(store):
    store.append("Inbox", [inbox_row("M-00002", sender="sales@timber.example", body="Invoice attached")])
    claude_answers(MatchResult(decision="not_an_order", order_id=None, customer_id=None, confidence="high", reason="Supplier invoice"))
    outcome = process_message(store, "M-00002")
    assert outcome.decision == "not_an_order" and outcome.suggestions == 1
    row = one(store, "Suggestions", message_id="M-00002")
    assert row["type"] == "not_an_order" and row["state"] == "pending"
    approve(store, row["suggestion_id"], "Alex")
    assert one(store, "Suggestions", message_id="M-00002")["state"] == "approved"


# --- Claude failing --------------------------------------------------------------

def test_ai_error_marks_message_and_batch_continues(store):
    store.append("Inbox", [inbox_row("M-00002", body="Hague Blue please", received_at="2026-12-16 10:00")])
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    claude_answers(
        anthropic.APIConnectionError(request=request),  # reading message 1 fails
        extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]),  # message 2 is read
        draft(),
    )
    seen = []

    outcomes = process_new_messages(store, on_progress=lambda done, total, outcome: seen.append((done, total)))

    assert [outcome.message_id for outcome in outcomes] == ["M-00001", "M-00002"]
    assert outcomes[0].error == "Can't reach Claude: check the internet connection"
    first = one(store, "Inbox", message_id="M-00001")
    assert first["processed"] == "error" and first["note"] == "Can't reach Claude: check the internet connection"
    assert rows(store, "Suggestions", message_id="M-00001") == []
    assert one(store, "Inbox", message_id="M-00002")["processed"] == "yes"
    assert len(rows(store, "Suggestions", message_id="M-00002")) == 1
    assert seen == [(1, 2), (2, 2)]


def test_error_message_can_be_retried(store):
    claude_answers(AIError("Claude is busy"))
    process_message(store, "M-00001")
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft())
    outcome = process_message(store, "M-00001")
    assert outcome.error is None
    inbox = one(store, "Inbox", message_id="M-00001")
    assert inbox["processed"] == "yes" and inbox["note"] == ""


def test_unexpected_problem_in_one_message_does_not_stop_the_batch(store, monkeypatch):
    store.append("Inbox", [inbox_row("M-00002", body="Hague Blue please", received_at="2026-12-16 10:00")])
    real_match = pipeline.match_message

    def broken_for_first(message, customers, orders):
        if message["message_id"] == "M-00001":
            raise KeyError("sender")
        return real_match(message, customers, orders)

    monkeypatch.setattr(pipeline, "match_message", broken_for_first)
    claude_answers(extracted([]), draft())
    outcomes = process_new_messages(store)
    assert "Unexpected problem" in outcomes[0].error
    assert one(store, "Inbox", message_id="M-00001")["processed"] == "error"
    assert one(store, "Inbox", message_id="M-00002")["processed"] == "yes"


def test_batch_carries_on_when_even_the_error_mark_cannot_be_saved(store, monkeypatch):
    """Google's rate limit can refuse the write that marks a message "error" too.
    That second failure must not stop the rest of the batch."""
    store.append("Inbox", [inbox_row("M-00002", body="Hague Blue please", received_at="2026-12-16 10:00")])
    real_update = store.update

    def update(tab, key, changes, expect=None):
        if tab == "Inbox" and key == {"message_id": "M-00001"}:
            raise RuntimeError("429 quota exceeded")
        return real_update(tab, key, changes, expect)

    monkeypatch.setattr(store, "update", update)
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft())

    outcomes = process_new_messages(store)

    assert [outcome.decision for outcome in outcomes] == ["error", "existing_order"]
    assert "429 quota exceeded" in outcomes[0].error
    assert one(store, "Inbox", message_id="M-00001")["processed"] == "no"  # left to try again
    assert one(store, "Inbox", message_id="M-00002")["processed"] == "yes"


def test_draft_failure_keeps_suggestions(store):
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), AIError("Claude returned an empty draft"))
    outcome = process_message(store, "M-00001")
    assert outcome.error == "Claude returned an empty draft" and outcome.draft_id is None
    assert len(rows(store, "Suggestions")) == 1
    inbox = one(store, "Inbox", message_id="M-00001")
    assert inbox["processed"] == "yes" and inbox["note"] == "Claude returned an empty draft"


# --- Drafts ------------------------------------------------------------------------

def test_draft_created_when_fields_missing(store):
    fake = claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft("Hi Jo, how wide?"))
    outcome = process_message(store, "M-00001")
    saved = one(store, "Drafts", draft_id=outcome.draft_id)
    assert outcome.draft_id == "D-00001"
    assert saved["order_id"] == "HM-1001" and saved["message_id"] == "M-00001"
    assert saved["channel"] == "email" and saved["body"] == "Hi Jo, how wide?" and saved["state"] == "draft"
    # Width is still missing; paint is not (its suggestion is waiting for approval).
    draft_prompt = fake.calls[1]["messages"][0]["content"]
    assert "Still needed from the customer:\n- Item 1: width_mm\n" in draft_prompt


def test_off_catalogue_suggestion_does_not_stop_the_chase_asking(store):
    """A colour we don't make can't be approved, so the customer still has to choose
    one of ours: the chase must ask for it (and so offer our colours) straight away."""
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 600})
    store.update("Inbox", {"message_id": "M-00001"}, {"body": "Stiffkey Blue please"})
    fake = claude_answers(extracted([finding("paint_colour", "Stiffkey Blue", "Stiffkey Blue please")]), draft())

    outcome = process_message(store, "M-00001")

    assert one(store, "Suggestions", field="paint_colour")["catalogue_check"] == "not_in_catalogue"
    assert outcome.draft_id == "D-00001"
    assert "- Item 1: paint_colour\n" in fake.calls[1]["messages"][0]["content"]


def test_off_catalogue_new_item_detail_is_still_chased(store):
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 600, "paint_colour": "Hague Blue"})
    store.update("Inbox", {"message_id": "M-00001"}, {"body": "Add a mirror cabinet in Stiffkey Blue"})
    fake = claude_answers(extracted(
        [finding("paint_colour", "Stiffkey Blue", "Stiffkey Blue", item_no=None, new_item_ref=1)],
        new_items=[NewItem(ref=1, product="mirror cabinet", quote="Add a mirror cabinet")]), draft())
    process_message(store, "M-00001")
    assert "- Item 2: width_mm, depth_mm, height_mm, paint_colour\n" in fake.calls[1]["messages"][0]["content"]


def test_draft_replies_to_the_person_who_wrote(store):
    store.update("Inbox", {"message_id": "M-00001"}, {"sender_name": "Rob Fletcher"})  # Jo's partner, from her email
    fake = claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft())
    process_message(store, "M-00001")
    assert "The latest message is from Rob Fletcher, not the customer: reply to them." in fake.calls[1]["messages"][0]["content"]


def test_no_draft_when_nothing_missing_and_no_questions(store):
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 600, "paint_colour": "Hague Blue"})
    fake = claude_answers(extracted([]))
    outcome = process_message(store, "M-00001")
    assert outcome.draft_id is None and len(fake.calls) == 1
    assert rows(store, "Drafts") == []


def test_cabinet_without_basin_details_is_not_chased(store):
    # A mirror cabinet has no basin, so blank stone, basin, taps and waste are fine.
    cabinet = {"order_id": "HM-1001", "item_no": 2, "product": "Mirror Cabinet", "width_mm": 600, "depth_mm": 200,
               "height_mm": 700, "paint_colour": "Hague Blue"}
    store.append("OrderItems", [cabinet])
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 600, "paint_colour": "Hague Blue"})
    fake = claude_answers(extracted([]))
    assert process_message(store, "M-00001").draft_id is None and len(fake.calls) == 1


def test_new_cabinet_is_chased_only_for_what_it_needs(store):
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 600, "paint_colour": "Hague Blue"})
    store.update("Inbox", {"message_id": "M-00001"}, {"body": "Could we add a mirror cabinet?"})
    fake = claude_answers(extracted(new_items=[NewItem(ref=1, product="mirror cabinet", quote="add a mirror cabinet")]), draft())
    process_message(store, "M-00001")
    prompt = fake.calls[1]["messages"][0]["content"]
    assert "- Item 2: width_mm, depth_mm, height_mm, paint_colour\n" in prompt


def test_customer_question_gets_a_draft_even_when_spec_complete(store):
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 600, "paint_colour": "Hague Blue"})
    claude_answers(extracted(questions=["Do you do matching mirrors?"]), draft("We do!"))
    assert process_message(store, "M-00001").draft_id == "D-00001"


# --- Approving and rejecting -----------------------------------------------------

def process_paint(store) -> str:
    """Process M-00001 into one Hague Blue paint suggestion; return its id."""
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft())
    process_message(store, "M-00001")
    return one(store, "Suggestions", field="paint_colour")["suggestion_id"]


def test_approve_writes_item_and_audit(store):
    suggestion_id = process_paint(store)
    approve(store, suggestion_id, "Alex")

    assert item(store)["paint_colour"] == "Hague Blue"
    change = one(store, "SpecChanges", change_id="SC-00001")
    assert change["order_id"] == "HM-1001" and change["item_no"] == 1 and change["field"] == "paint_colour"
    assert change["old_value"] == "" and change["new_value"] == "Hague Blue"
    assert change["source_message_id"] == "M-00001" and change["quote"] == "Hague Blue please"
    assert change["approved_by"] == "Alex" and change["approved_at"].startswith("20")
    suggestion = one(store, "Suggestions", suggestion_id=suggestion_id)
    assert suggestion["state"] == "approved" and suggestion["reviewed_by"] == "Alex"
    assert len(suggestion["reviewed_at"]) == len("2026-12-16 09:30")


def test_approve_refuses_when_sheet_changed(store):
    suggestion_id = process_paint(store)
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"paint_colour": "Chalk White"})  # typed by hand

    with pytest.raises(ChangedInSheet) as raised:
        approve(store, suggestion_id, "Alex")

    assert raised.value.field == "paint_colour" and raised.value.actual == "Chalk White"
    assert item(store)["paint_colour"] == "Chalk White"
    suggestion = one(store, "Suggestions", suggestion_id=suggestion_id)
    assert suggestion["state"] == "pending"
    assert suggestion["note"] == "Changed in the Sheet since this was suggested (now: Chalk White)"
    assert rows(store, "SpecChanges") == []


def test_approve_number_column_is_not_a_false_change(store):
    # The Sheet holds the number 600; the suggestion stored it as the text "600".
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 600})
    claude_answers(extracted([finding("width_mm", "70cm", "60cm wide")]), draft())
    process_message(store, "M-00001")
    suggestion = one(store, "Suggestions", field="width_mm")
    assert suggestion["old_value"] == "600"

    approve(store, suggestion["suggestion_id"], "Alex")
    assert item(store)["width_mm"] == 700


def test_edited_value_must_pass_catalogue(store):
    suggestion_id = process_paint(store)
    with pytest.raises(ValueError, match="not in the catalogue"):
        approve(store, suggestion_id, "Alex", edited_value="Sage Mist")
    assert item(store)["paint_colour"] == ""

    approve(store, suggestion_id, "Alex", edited_value="chalk white")
    assert item(store)["paint_colour"] == "Chalk White"
    assert one(store, "Suggestions", suggestion_id=suggestion_id)["state"] == "edited"
    assert one(store, "SpecChanges", change_id="SC-00001")["new_value"] == "Chalk White"


def test_off_catalogue_suggestion_must_be_edited_before_approval(store):
    claude_answers(extracted([finding("paint_colour", "Sage Mist", "Sage Mist")]), draft())
    process_message(store, "M-00001")
    suggestion_id = one(store, "Suggestions", field="paint_colour")["suggestion_id"]
    with pytest.raises(ValueError):
        approve(store, suggestion_id, "Alex")
    assert item(store)["paint_colour"] == ""


def test_only_pending_suggestions_can_be_reviewed(store):
    suggestion_id = process_paint(store)
    reject(store, suggestion_id, "Alex")
    suggestion = one(store, "Suggestions", suggestion_id=suggestion_id)
    assert suggestion["state"] == "rejected" and suggestion["reviewed_by"] == "Alex"
    assert item(store)["paint_colour"] == ""
    with pytest.raises(ValueError, match=f"Suggestion {suggestion_id} is already rejected"):
        approve(store, suggestion_id, "Alex")
    with pytest.raises(ValueError, match="already rejected"):
        reject(store, suggestion_id, "Alex")


def test_approve_all_safe_skips_low_confidence(store):
    claude_answers(extracted([
        finding("paint_colour", "Hague Blue", "Hague Blue please"),
        finding("width_mm", "60cm", "60cm wide", confidence="low"),
    ]), draft())
    process_message(store, "M-00001")

    assert approve_all_safe(store, "M-00001", "Alex") == 1

    assert item(store)["paint_colour"] == "Hague Blue" and item(store)["width_mm"] is None
    assert one(store, "Suggestions", field="width_mm")["state"] == "pending"


def test_approve_all_safe_skips_rows_changed_in_sheet(store):
    process_paint(store)
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"paint_colour": "Chalk White"})
    assert approve_all_safe(store, "M-00001", "Alex") == 0
    assert item(store)["paint_colour"] == "Chalk White"


# --- New items, new customers and new contact details ----------------------------

def test_new_item_then_fields(store):
    claude_answers(extracted(
        findings=[finding("paint_colour", "Chalk White", "second one in Chalk White", item_no=None, new_item_ref=1),
                  finding("product", "Vanity Unit", "another vanity unit", item_no=None, new_item_ref=1)],
        new_items=[NewItem(ref=1, product="vanity unit", quote="another vanity unit")],
    ), draft())
    store.update("Inbox", {"message_id": "M-00001"}, {"body": "I'd like another vanity unit, the second one in Chalk White"})
    process_message(store, "M-00001")

    new_item = one(store, "Suggestions", type="new_item")
    assert new_item["value"] == "Vanity Unit" and new_item["item_no"] is None and "ref=1" in new_item["note"]
    field_row = one(store, "Suggestions", type="new_item_field")  # the product finding repeats the new item, so it is skipped
    assert field_row["field"] == "paint_colour" and field_row["item_no"] is None and "ref=1" in field_row["note"]
    with pytest.raises(ValueError):
        approve(store, field_row["suggestion_id"], "Alex")  # its item does not exist yet

    approve(store, new_item["suggestion_id"], "Alex")
    assert item(store, 2)["product"] == "Vanity Unit"
    moved = one(store, "Suggestions", suggestion_id=field_row["suggestion_id"])
    assert moved["type"] == "field_update" and moved["item_no"] == 2 and moved["state"] == "pending"

    approve(store, field_row["suggestion_id"], "Alex")
    assert item(store, 2)["paint_colour"] == "Chalk White"


def test_new_enquiry_creates_customer_and_order(store):
    body = "Hello, I'm Sam Patel (LS6 2AB). I'd like a vanity unit, 120cm wide please."
    store.append("Inbox", [inbox_row("M-00002", sender="+44 7700 900999", channel="whatsapp", body=body)])
    fake = claude_answers(
        MatchResult(decision="new_enquiry", order_id=None, customer_id=None, confidence="high", reason="New customer"),
        extracted(
            findings=[finding("width_mm", "120cm", "120cm wide", item_no=None, new_item_ref=1)],
            new_items=[NewItem(ref=1, product="Vanity Unit", quote="I'd like a vanity unit")],
            contact=Contact(name="Sam Patel", email=None, phone=None, instagram=None, postcode="LS6 2AB"),
            questions=["How long does it take?"],
        ),
        draft("Hi Sam, thanks for getting in touch"),
    )
    outcome = process_message(store, "M-00002")
    assert outcome.decision == "new_enquiry" and outcome.draft_id == "D-00001"
    draft_prompt = fake.calls[2]["messages"][0]["content"]
    assert "Sam Patel" in draft_prompt and "How long does it take?" in draft_prompt
    assert one(store, "Drafts", draft_id="D-00001")["order_id"] == ""  # no order yet

    enquiry = one(store, "Suggestions", type="new_enquiry")
    details = json.loads(enquiry["value"])
    assert details["name"] == "Sam Patel" and details["sender"] == "+44 7700 900999"
    assert enquiry["order_id"] == ""

    approve(store, enquiry["suggestion_id"], "Alex")

    customer = one(store, "Customers", customer_id="C-0002")
    assert customer["name"] == "Sam Patel" and customer["whatsapp"] == "+44 7700 900999" and customer["postcode"] == "LS6 2AB"
    order = one(store, "Orders", order_id="HM-1002")
    assert order["customer_id"] == "C-0002" and order["status"] == "Enquiry" and order["created"] == "2026-12-16"
    assert one(store, "Inbox", message_id="M-00002")["matched_order_id"] == "HM-1002"
    assert one(store, "Drafts", draft_id="D-00001")["order_id"] == "HM-1002"
    assert {row["order_id"] for row in rows(store, "Suggestions", message_id="M-00002") if row["type"] != "new_enquiry"} == {"HM-1002"}

    # The rest of the chain now works: item first, then its width.
    approve(store, one(store, "Suggestions", type="new_item")["suggestion_id"], "Alex")
    approve(store, one(store, "Suggestions", field="width_mm")["suggestion_id"], "Alex")
    assert one(store, "OrderItems", order_id="HM-1002", item_no=1)["width_mm"] == 1200


def test_new_item_waits_for_its_enquiry(store):
    store.append("Inbox", [inbox_row("M-00002", sender="new@example.com", body="A vanity unit please")])
    claude_answers(
        MatchResult(decision="new_enquiry", order_id=None, customer_id=None, confidence="high", reason="New"),
        extracted(new_items=[NewItem(ref=1, product="Vanity Unit", quote="A vanity unit please")]),
        draft(),
    )
    process_message(store, "M-00002")
    with pytest.raises(ValueError, match="new enquiry first"):
        approve(store, one(store, "Suggestions", type="new_item")["suggestion_id"], "Alex")


def test_rejecting_an_enquiry_rejects_its_items(store):
    store.append("Inbox", [inbox_row("M-00002", sender="new@example.com", body="A vanity unit please")])
    claude_answers(
        MatchResult(decision="new_enquiry", order_id=None, customer_id=None, confidence="high", reason="New"),
        extracted(new_items=[NewItem(ref=1, product="Vanity Unit", quote="A vanity unit please")]),
        draft(),
    )
    process_message(store, "M-00002")
    reject(store, one(store, "Suggestions", type="new_enquiry")["suggestion_id"], "Alex")
    assert {row["state"] for row in rows(store, "Suggestions", message_id="M-00002")} == {"rejected"}


def test_link_sender_saves_whatsapp(store):
    store.append("Inbox", [inbox_row("M-00002", sender="+44 7700 900555", channel="whatsapp", body="Jo here, new phone")])
    claude_answers(
        MatchResult(decision="existing_order", order_id="HM-1001", customer_id="C-0001", confidence="high", reason="Signed Jo"),
        extracted([]),
        draft(),
    )
    process_message(store, "M-00002")

    link = one(store, "Suggestions", type="link_sender")
    assert link["value"] == "+44 7700 900555" and link["order_id"] == "HM-1001"
    approve(store, link["suggestion_id"], "Alex")
    assert one(store, "Customers", customer_id="C-0001")["whatsapp"] == "+44 7700 900555"


def test_link_sender_refuses_to_overwrite_a_contact(store):
    store.append("Inbox", [inbox_row("M-00002", sender="+44 7700 900555", channel="whatsapp", body="Jo here")])
    claude_answers(
        MatchResult(decision="existing_order", order_id="HM-1001", customer_id="C-0001", confidence="high", reason="Signed Jo"),
        extracted([]),
        draft(),
    )
    process_message(store, "M-00002")
    store.update("Customers", {"customer_id": "C-0001"}, {"whatsapp": "07700 900111"})
    with pytest.raises(ChangedInSheet):
        approve(store, one(store, "Suggestions", type="link_sender")["suggestion_id"], "Alex")
    assert one(store, "Customers", customer_id="C-0001")["whatsapp"] == "07700 900111"


def test_known_sender_gets_no_link_suggestion(store):
    claude_answers(extracted([]), draft())
    process_message(store, "M-00001")
    assert rows(store, "Suggestions", type="link_sender") == []


# --- When Claude is unsure which order --------------------------------------------

def unsure_message(store) -> str:
    store.append("Inbox", [inbox_row("M-00002", sender="+44 7700 900777", channel="whatsapp", body="Hague Blue please")])
    claude_answers(MatchResult(decision="unsure", order_id=None, customer_id=None, confidence="low", reason="Could be HM-1001"))
    process_message(store, "M-00002")
    return one(store, "Suggestions", type="pick_order")["suggestion_id"]


def test_unsure_creates_pick_order(store):
    suggestion_id = unsure_message(store)
    assert one(store, "Suggestions", suggestion_id=suggestion_id)["note"] == "Could be HM-1001"


def test_pick_order_must_name_a_real_order(store):
    suggestion_id = unsure_message(store)
    with pytest.raises(ValueError):
        approve(store, suggestion_id, "Alex", edited_value="HM-9999")
    with pytest.raises(ValueError):
        approve(store, suggestion_id, "Alex")
    assert one(store, "Suggestions", suggestion_id=suggestion_id)["state"] == "pending"


def test_pick_order_reads_the_message_for_that_order(store):
    suggestion_id = unsure_message(store)
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft())

    approve(store, suggestion_id, "Alex", edited_value="HM-1001")

    assert one(store, "Inbox", message_id="M-00002")["matched_order_id"] == "HM-1001"
    assert one(store, "Suggestions", suggestion_id=suggestion_id)["state"] == "approved"
    paint = one(store, "Suggestions", field="paint_colour")
    assert paint["order_id"] == "HM-1001" and paint["state"] == "pending"
    assert one(store, "Suggestions", type="link_sender")["value"] == "+44 7700 900777"
    assert one(store, "Drafts", message_id="M-00002")["order_id"] == "HM-1001"


def test_pick_order_stays_pending_if_reading_fails(store):
    suggestion_id = unsure_message(store)
    claude_answers(AIError("Claude is busy"))
    with pytest.raises(AIError):
        approve(store, suggestion_id, "Alex", edited_value="HM-1001")
    assert one(store, "Suggestions", suggestion_id=suggestion_id)["state"] == "pending"


# --- Order status ---------------------------------------------------------------------

COMPLETE_ITEM = {**ITEM, "width_mm": 600, "paint_colour": "Hague Blue"}
CABINET = {"order_id": "HM-1001", "item_no": 2, "product": "Mirror Cabinet", "width_mm": 600, "depth_mm": 200,
           "height_mm": 700, "paint_colour": "Hague Blue", "stone_top": "", "basin": "", "taps": "", "waste": ""}


@pytest.mark.parametrize("status, items, expected", [
    ("Spec in progress", [COMPLETE_ITEM], "Quoted"),
    ("Awaiting customer", [COMPLETE_ITEM], "Quoted"),
    ("Spec in progress", [ITEM], "Awaiting customer"),
    ("Enquiry", [COMPLETE_ITEM, ITEM], "Awaiting customer"),
    ("Awaiting customer", [ITEM], None),
    ("Quoted", [ITEM], None),
    ("Spec in progress", [], None),
    ("Spec in progress", [COMPLETE_ITEM, CABINET], "Quoted"),  # a cabinet needs no basin details
])
def test_suggest_next_status(status, items, expected):
    assert suggest_next_status({**ORDER, "status": status}, items) == expected


def test_set_status(store):
    set_status(store, "HM-1001", "Awaiting customer")
    assert one(store, "Orders", order_id="HM-1001")["status"] == "Awaiting customer"
    with pytest.raises(ValueError):
        set_status(store, "HM-1001", "Done-ish")


# --- Fix round 1: never duplicate, urgent notes, edge cases ---------------------------

def fail_draft_saving_once(store, monkeypatch):
    """Make the next append to Drafts blow up, as a Sheet API error would."""
    real_append = store.append
    failed = []

    def append(tab, new_rows):
        if tab == "Drafts" and not failed:
            failed.append(tab)
            raise RuntimeError("Sheet quota exceeded")
        return real_append(tab, new_rows)

    monkeypatch.setattr(store, "append", append)


def test_retry_after_late_failure_does_not_save_suggestions_twice(store, monkeypatch):
    fail_draft_saving_once(store, monkeypatch)
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft())
    first = process_new_messages(store)[0]
    assert first.error == "Unexpected problem: Sheet quota exceeded"
    assert one(store, "Inbox", message_id="M-00001")["processed"] == "error"

    fake = claude_answers()  # Claude must not be asked again
    outcome = process_message(store, "M-00001")

    assert fake.calls == []
    assert len(rows(store, "Suggestions", message_id="M-00001")) == 1
    inbox = one(store, "Inbox", message_id="M-00001")
    assert inbox["processed"] == "yes"
    assert inbox["note"] == "Suggestions already saved; draft not made: Unexpected problem: Sheet quota exceeded"
    assert outcome.error == inbox["note"]


def test_pick_order_retry_does_not_save_suggestions_twice(store, monkeypatch):
    suggestion_id = unsure_message(store)
    fail_draft_saving_once(store, monkeypatch)
    claude_answers(extracted([finding("paint_colour", "Hague Blue", "Hague Blue please")]), draft())
    with pytest.raises(RuntimeError):
        approve(store, suggestion_id, "Alex", edited_value="HM-1001")
    assert one(store, "Suggestions", suggestion_id=suggestion_id)["state"] == "pending"

    fake = claude_answers()
    approve(store, suggestion_id, "Alex", edited_value="HM-1001")

    assert fake.calls == []
    assert len(rows(store, "Suggestions", field="paint_colour")) == 1
    assert one(store, "Inbox", message_id="M-00002")["matched_order_id"] == "HM-1001"
    assert one(store, "Suggestions", suggestion_id=suggestion_id)["state"] == "approved"


def test_second_enquiry_from_same_new_sender_is_refused(store):
    for message_id in ("M-00002", "M-00003"):
        store.append("Inbox", [inbox_row(message_id, sender="new@example.com", body="A vanity unit please")])
        claude_answers(
            MatchResult(decision="new_enquiry", order_id=None, customer_id=None, confidence="high", reason="New"),
            extracted(contact=Contact(name="Ali New", email=None, phone=None, instagram=None, postcode=None)),
        )
        process_message(store, message_id)
    first, second = rows(store, "Suggestions", type="new_enquiry")
    approve(store, first["suggestion_id"], "Alex")

    with pytest.raises(ValueError, match="Reject this one; their first enquiry created C-0002") as refused:
        approve(store, second["suggestion_id"], "Alex")
    assert "new@example.com" not in str(refused.value)  # contact details stay off the screen

    assert len(rows(store, "Customers")) == 2 and len(rows(store, "Orders")) == 2
    assert one(store, "Suggestions", suggestion_id=second["suggestion_id"])["state"] == "pending"


def test_enquiry_finding_without_item_ref_is_dropped(store):
    store.append("Inbox", [inbox_row("M-00002", sender="new@example.com", body="Hague Blue please")])
    claude_answers(
        MatchResult(decision="new_enquiry", order_id=None, customer_id=None, confidence="high", reason="New"),
        extracted([finding("paint_colour", "Hague Blue", "Hague Blue please", item_no=1)]),
    )
    outcome = process_message(store, "M-00002")
    assert outcome.suggestions == 1
    assert [row["type"] for row in rows(store, "Suggestions", message_id="M-00002")] == ["new_enquiry"]


def test_urgent_goes_first_in_the_inbox_note(store):
    store.update("Inbox", {"message_id": "M-00001"}, {"note": "Called on Friday"})
    claude_answers(extracted(urgent_reason="Fitter booked for Monday"), draft())
    process_message(store, "M-00001")
    assert one(store, "Inbox", message_id="M-00001")["note"] == "URGENT: Fitter booked for Monday | Called on Friday"


def test_urgent_and_draft_error_share_the_note(store):
    claude_answers(extracted(urgent_reason="Water leak"), AIError("Claude returned an empty draft"))
    process_message(store, "M-00001")
    assert one(store, "Inbox", message_id="M-00001")["note"] == "URGENT: Water leak | Claude returned an empty draft"


def test_no_link_sender_when_the_channel_cell_is_filled(store):
    store.update("Customers", {"customer_id": "C-0001"}, {"whatsapp": "07700 900111"})
    store.append("Inbox", [inbox_row("M-00002", sender="+44 7700 900555", channel="whatsapp", body="Jo here")])
    claude_answers(
        MatchResult(decision="existing_order", order_id="HM-1001", customer_id="C-0001", confidence="high", reason="Signed Jo"),
        extracted([]),
        draft(),
    )
    process_message(store, "M-00002")
    assert rows(store, "Suggestions", type="link_sender") == []


def test_value_already_in_the_sheet_is_approved_without_a_write(store):
    suggestion_id = process_paint(store)
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"paint_colour": "Hague Blue"})  # typed by hand

    approve(store, suggestion_id, "Alex")

    suggestion = one(store, "Suggestions", suggestion_id=suggestion_id)
    assert suggestion["state"] == "approved" and "already in the sheet" in suggestion["note"].lower()
    assert item(store)["paint_colour"] == "Hague Blue"
    assert one(store, "SpecChanges", change_id="SC-00001")["new_value"] == "Hague Blue"


def test_approve_all_safe_skips_values_the_rules_now_refuse(store):
    process_paint(store)
    store.replace_all("Catalogue", [row for row in CATALOGUE if row["name"] != "Hague Blue"])
    assert approve_all_safe(store, "M-00001", "Alex") == 0
    assert one(store, "Suggestions", field="paint_colour")["state"] == "pending"
