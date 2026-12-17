"""Inbox & approvals: every AI suggestion is shown with its evidence, and nothing is written until a person clicks."""

from common import check_chips, highlight_quotes, plain

from orderdesk.ai.client import AIError
from orderdesk.ai.schemas import ExtractResult
from orderdesk.pipeline import process_new_messages
from orderdesk.store.base import RowNotFound
from tests.app.conftest import DRAFT, URGENT_EXTRACT, urgent_order_store

INBOX_PAGE = "pages/1_Inbox.py"


def new_messages(store) -> list[dict]:
    return [row for row in store.read("Inbox") if row["processed"] == "no"]


def pending(store, kind: str | None = None) -> list[dict]:
    return [row for row in store.read("Suggestions")
            if row["state"] == "pending" and (kind is None or row["type"] == kind)]


def first_field_update(store) -> dict:
    """A pending field change on an existing order (the fake always suggests paint for item 1)."""
    return next(row for row in pending(store, "field_update") if row["order_id"])


def item_of(store, suggestion: dict) -> dict:
    return next(row for row in store.read("OrderItems")
                if row["order_id"] == suggestion["order_id"] and row["item_no"] == suggestion["item_no"])


def suggestion_by_id(store, suggestion_id: str) -> dict:
    return next(row for row in store.read("Suggestions") if row["suggestion_id"] == suggestion_id)


def all_text(app) -> str:
    return "\n".join(element.value for element in [*app.markdown, *app.caption, *app.text, *app.page_link])


# --- Small helpers, tested directly ---------------------------------------------------------

def test_highlight_escapes_the_body_before_marking_quotes():
    body = "<script>alert('hi')</script> Hague Green please"

    shown = highlight_quotes(body, ["Hague Green"])

    assert "<script>" not in shown
    assert "&lt;script&gt;" in shown
    assert "<mark>Hague Green</mark>" in shown


def test_highlight_leaves_no_raw_tag_from_the_body_or_the_quotes():
    body = "<script>alert(1)</script> and <img src=x onerror=alert(1)> Hague Green"
    quotes = ["<img src=x onerror=alert(1)>", "Hague Green"]

    shown = highlight_quotes(body, quotes)

    # Only our own tags may appear: strip them, and no "<" or ">" may be left.
    assert "<" not in shown.replace("<mark>", "").replace("</mark>", "")
    assert "&lt;img src=x onerror=alert(1)&gt;" in shown
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in shown


def test_highlight_quote_with_special_characters_is_escaped_the_same_way():
    shown = highlight_quotes("Farrow & Ball <Hague Green>", ["Farrow & Ball"])

    assert shown.startswith("<mark>Farrow &amp; Ball</mark>")
    assert "&lt;Hague Green&gt;" in shown


def test_highlight_merges_overlapping_quotes_and_ignores_missing_ones():
    shown = highlight_quotes("make it 600 wide in Hague Green", ["600 wide", "it 600", "not here", ""])

    assert shown == "make <mark>it 600 wide</mark> in Hague Green"


def test_highlight_never_cuts_an_escaped_character_in_half():
    assert highlight_quotes("A & B", ["amp"]) == "A &amp; B"
    assert highlight_quotes("Farrow & Ball", ["& Ball"]) == "Farrow <mark>&amp; Ball</mark>"


def test_plain_escapes_every_markdown_character():
    assert plain("**Sale** [x](http://e.com) $5 #1") == "\\*\\*Sale\\*\\* \\[x\\]\\(http\\://e\\.com\\) \\$5 \\#1"
    assert plain(None) == ""


def test_highlight_keeps_line_breaks():
    assert highlight_quotes("line one\nline two", []) == "line one<br>line two"


def test_safe_suggestion_gets_three_blue_chips():
    chips = check_chips({"confidence": "high", "catalogue_check": "ok", "quote_ok": "yes"})

    assert [colour for colour, _text in chips] == ["blue", "blue", "blue"]  # Egyptian Blue in the theme
    assert all(text for _colour, text in chips)  # the reason is written out, not only coloured


def test_doubtful_suggestions_get_amber_and_red_chips():
    amber = check_chips({"confidence": "medium", "catalogue_check": "out_of_range", "quote_ok": "yes"})
    red = check_chips({"confidence": "low", "catalogue_check": "not_in_catalogue", "quote_ok": "no"})

    assert [colour for colour, _text in amber] == ["orange", "orange", "blue"]
    assert [colour for colour, _text in red] == ["red", "red", "red"]
    assert check_chips({"confidence": "high", "catalogue_check": "unreadable", "quote_ok": "yes"})[1][0] == "orange"


# --- The page --------------------------------------------------------------------------------

def test_inbox_on_the_demo_data_shows_new_messages_and_ai_cost(seeded_store, open_page):
    app = open_page(seeded_store, INBOX_PAGE).run()

    assert not app.exception
    assert app.metric[0].label == "New messages"
    assert app.metric[0].value == "30"
    assert "AI cost this session: about £0.00 (estimate)" in all_text(app)
    assert app.toggle(key="auto_process").value is False


def test_process_new_messages_reads_all_30_and_shows_pending_suggestions(seeded_store, open_page):
    app = open_page(seeded_store, INBOX_PAGE, timeout=180).run()

    app.button(key="process").click().run()

    assert not app.exception
    assert new_messages(seeded_store) == []
    assert pending(seeded_store)
    assert len(app.expander) > 0  # one expander per message with suggestions waiting
    assert "Hague Green" in all_text(app)


def test_approve_writes_the_value_to_the_item_and_records_the_reviewer(processed_store, open_page):
    suggestion = first_field_update(processed_store)
    app = open_page(processed_store, INBOX_PAGE).run()

    app.button(key=f"approve_{suggestion['suggestion_id']}").click().run()

    assert not app.exception
    assert item_of(processed_store, suggestion)["paint_colour"] == "Hague Green"
    saved = suggestion_by_id(processed_store, suggestion["suggestion_id"])
    assert (saved["state"], saved["reviewed_by"]) == ("approved", "Priya")
    assert [toast.value for toast in app.toast] == ["Approved by Priya."]


def test_reviewer_chosen_in_the_sidebar_is_recorded(processed_store, open_page):
    suggestion = first_field_update(processed_store)
    app = open_page(processed_store, INBOX_PAGE).run()

    app.sidebar.selectbox[0].select("Sam").run()
    app.button(key=f"reject_{suggestion['suggestion_id']}").click().run()

    saved = suggestion_by_id(processed_store, suggestion["suggestion_id"])
    assert (saved["state"], saved["reviewed_by"]) == ("rejected", "Sam")
    assert item_of(processed_store, suggestion)["paint_colour"] != "Hague Green"


def test_edit_saves_the_persons_value_instead(processed_store, open_page):
    suggestion = first_field_update(processed_store)
    sid = suggestion["suggestion_id"]
    app = open_page(processed_store, INBOX_PAGE).run()

    app.button(key=f"edit_{sid}").click().run()
    app.text_input(key=f"edited_{sid}").input("Lamp Black")
    app.button(key=f"save_{sid}").click().run()

    assert not app.exception
    assert item_of(processed_store, suggestion)["paint_colour"] == "Lamp Black"
    assert suggestion_by_id(processed_store, sid)["state"] == "edited"


def test_sheet_edited_since_the_suggestion_shows_a_warning_and_writes_nothing(processed_store, open_page):
    suggestion = first_field_update(processed_store)
    key = {"order_id": suggestion["order_id"], "item_no": suggestion["item_no"]}
    app = open_page(processed_store, INBOX_PAGE).run()
    processed_store.update("OrderItems", key, {"paint_colour": "Library Red"})  # someone types in the Sheet

    app.button(key=f"approve_{suggestion['suggestion_id']}").click().run()

    assert not app.exception
    assert any("changed in the Sheet" in warning.value for warning in app.warning)
    assert item_of(processed_store, suggestion)["paint_colour"] == "Library Red"
    assert suggestion_by_id(processed_store, suggestion["suggestion_id"])["state"] == "pending"


def test_sheet_text_in_a_not_saved_warning_is_escaped(processed_store, open_page):
    suggestion = first_field_update(processed_store)
    key = {"order_id": suggestion["order_id"], "item_no": suggestion["item_no"]}
    app = open_page(processed_store, INBOX_PAGE).run()
    processed_store.update("OrderItems", key, {"paint_colour": "**Red** [x](http://evil.example)"})

    app.button(key=f"approve_{suggestion['suggestion_id']}").click().run()

    warning = next(warning.value for warning in app.warning if "changed in the Sheet" in warning.value)
    assert "\\*\\*Red\\*\\*" in warning and "](http" not in warning


def test_a_refused_value_is_shown_escaped(processed_store, open_page):
    sid = first_field_update(processed_store)["suggestion_id"]
    app = open_page(processed_store, INBOX_PAGE).run()

    app.button(key=f"edit_{sid}").click().run()
    app.text_input(key=f"edited_{sid}").input("**Bad** [x](http://evil.example)")
    app.button(key=f"save_{sid}").click().run()

    warning = next(warning.value for warning in app.warning if "Not saved" in warning.value)
    assert "\\*\\*Bad\\*\\*" in warning and "](http" not in warning


def test_approve_all_safe_ones_skips_changes_whose_quote_was_not_found(processed_store, open_page):
    suggestion = first_field_update(processed_store)  # the fake's quote isn't in the real message
    app = open_page(processed_store, INBOX_PAGE).run()

    app.button(key=f"approve_all_{suggestion['message_id']}").click().run()

    assert suggestion_by_id(processed_store, suggestion["suggestion_id"])["state"] == "pending"
    assert any("None of these is safe" in toast.value for toast in app.toast)


def test_approve_all_safe_ones_approves_the_messages_safe_changes(processed_store, open_page):
    suggestion = first_field_update(processed_store)
    processed_store.update("Suggestions", {"suggestion_id": suggestion["suggestion_id"]}, {"quote_ok": "yes"})
    app = open_page(processed_store, INBOX_PAGE).run()

    app.button(key=f"approve_all_{suggestion['message_id']}").click().run()

    assert not app.exception
    assert suggestion_by_id(processed_store, suggestion["suggestion_id"])["state"] == "approved"
    assert any("Approved 1 safe changes" in toast.value for toast in app.toast)


def test_pick_order_reads_the_message_for_the_chosen_order(processed_store, open_page, fake_claude):
    pick = pending(processed_store, "pick_order")[0]
    open_order = next(row for row in processed_store.read("Orders") if row["status"] == "Spec in progress")
    app = open_page(processed_store, INBOX_PAGE).run()

    assert app.button(key=f"approve_{pick['suggestion_id']}").disabled  # nothing chosen yet

    app.selectbox(key=f"order_for_{pick['suggestion_id']}").set_value(open_order["order_id"]).run()
    app.button(key=f"approve_{pick['suggestion_id']}").click().run()

    assert not app.exception
    assert suggestion_by_id(processed_store, pick["suggestion_id"])["state"] == "approved"
    message = next(row for row in processed_store.read("Inbox") if row["message_id"] == pick["message_id"])
    assert message["matched_order_id"] == open_order["order_id"]


def test_new_enquiry_card_shows_contact_details_and_create_makes_the_order(make_store, open_page):
    store = make_store(
        Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "email", "sender": "sam@example.com",
                "sender_name": "Sam Okafor", "body": "Hello, I'd like a vanity unit.", "processed": "yes"}],
        Suggestions=[{"suggestion_id": "S-00001", "message_id": "M-00001", "type": "new_enquiry", "state": "pending",
                      "value": '{"name": "Sam Okafor", "postcode": "SW18 2PT", "sender": "sam@example.com"}'}],
    )
    app = open_page(store, INBOX_PAGE).run()
    assert "SW18 2PT" in all_text(app)

    app.button(key="approve_S-00001").click().run()

    assert not app.exception
    assert [row["name"] for row in store.read("Customers")] == ["Sam Okafor"]
    assert [row["status"] for row in store.read("Orders")] == ["Enquiry"]


def test_customer_text_is_escaped_and_the_quote_highlighted(make_store, open_page):
    store = make_store(
        Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "email", "sender": "jo@example.com",
                "body": "<script>alert('x')</script> Hague Green please", "processed": "yes", "matched_order_id": "HM-1001"}],
        Suggestions=[{"suggestion_id": "S-00001", "message_id": "M-00001", "order_id": "HM-1001", "item_no": 1,
                      "type": "field_update", "field": "paint_colour", "value": "Hague Green", "old_value": "",
                      "quote": "Hague Green", "confidence": "high", "catalogue_check": "ok", "quote_ok": "yes",
                      "state": "pending"}],
    )
    app = open_page(store, INBOX_PAGE).run()

    assert not app.exception
    bodies = [element.value for element in app.html if "alert" in element.value]
    assert bodies
    assert "<script>" not in bodies[0]
    assert "&lt;script&gt;" in bodies[0]
    assert "<mark>Hague Green</mark>" in bodies[0]
    assert not any("alert" in element.value for element in app.markdown)  # the body never goes through Markdown


def test_markdown_in_a_message_stays_plain_text(make_store, open_page):
    store = make_store(
        Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "email", "sender": "jo@example.com",
                "sender_name": "**Boss** [click](http://example.com)", "subject": "# Big news",
                "body": "Look ![x](http://example.com/p.png) and [here](http://example.com) for $5 and $6", "processed": "yes"}],
        Suggestions=[{"suggestion_id": "S-00001", "message_id": "M-00001", "type": "not_an_order", "state": "pending",
                      "note": "Looks like *spam*"}],
    )
    app = open_page(store, INBOX_PAGE).run()

    assert not app.exception
    body = next(element.value for element in app.html if "example.com/p.png" in element.value)
    assert "<img" not in body and "<a " not in body
    assert "![x](http://example.com/p.png)" in body  # shown exactly as the customer typed it
    assert app.expander[0].label.startswith("\\*\\*Boss\\*\\* \\[click\\]")  # Markdown characters escaped
    assert any(element.value == "**\\# Big news**" for element in app.markdown)


def test_a_hand_typed_channel_is_shown_escaped(make_store, open_page):
    store = make_store(
        Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "[web](http://evil.example)",
                "sender": "jo@example.com", "body": "Hello", "processed": "yes"}],
        Suggestions=[{"suggestion_id": "S-00001", "message_id": "M-00001", "type": "not_an_order", "state": "pending"}],
    )
    app = open_page(store, INBOX_PAGE).run()

    assert not app.exception
    assert any(caption.value.startswith("\\[web\\]") for caption in app.caption)
    assert not any("](http" in caption.value for caption in app.caption)


def test_messages_claude_could_not_read_are_listed_with_a_retry_button(make_store, open_page):
    store = make_store(Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "email",
                               "sender": "jo@example.com", "body": "Hi", "processed": "error",
                               "note": "Claude is busy (status 529): try again in a minute"}])
    app = open_page(store, INBOX_PAGE).run()
    assert "try again in a minute" in all_text(app)

    app.button(key="retry_M-00001").click().run()

    assert not app.exception
    message = store.read("Inbox")[0]
    assert (message["processed"], message["note"]) == ("no", "")


def test_auto_process_toggle_reads_new_messages_when_turned_on(make_store, open_page):
    store = make_store(Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "email",
                               "sender": "stranger@example.com", "body": "Do you make wall units?", "processed": "no"}])
    app = open_page(store, INBOX_PAGE).run()
    assert len(new_messages(store)) == 1  # off by default: nothing read yet

    app.toggle(key="auto_process").set_value(True).run()

    assert not app.exception
    assert new_messages(store) == []
    assert "Last automatic run" in all_text(app)


def test_inbox_with_an_empty_sheet_shows_an_empty_state(empty_store, open_page):
    app = open_page(empty_store, INBOX_PAGE).run()

    assert not app.exception
    assert app.metric[0].value == "0"
    assert "Nothing waiting for approval." in all_text(app)


def test_retry_on_a_message_deleted_from_the_sheet_says_so(make_store, open_page, monkeypatch):
    store = make_store(Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "email",
                               "sender": "jo@example.com", "body": "Hi", "processed": "error", "note": "Claude is busy"}])
    app = open_page(store, INBOX_PAGE).run()

    def row_gone(*args, **kwargs):
        raise RowNotFound("Inbox: no row with message_id M-00001")

    # The row is deleted in the Sheet between the page being drawn and the click being handled.
    monkeypatch.setattr(store, "update", row_gone)

    app.button(key="retry_M-00001").click().run()

    assert not app.exception
    assert any("no longer in the Sheet" in warning.value for warning in app.warning)


def test_a_value_the_rules_refuse_shows_a_warning_and_writes_nothing(processed_store, open_page):
    suggestion = first_field_update(processed_store)
    sid = suggestion["suggestion_id"]
    app = open_page(processed_store, INBOX_PAGE).run()

    app.button(key=f"edit_{sid}").click().run()
    app.text_input(key=f"edited_{sid}").input("Stiffkey Blue")
    app.button(key=f"save_{sid}").click().run()

    assert not app.exception
    assert any("not in the catalogue" in warning.value for warning in app.warning)
    assert item_of(processed_store, suggestion)["paint_colour"] != "Stiffkey Blue"
    assert suggestion_by_id(processed_store, sid)["state"] == "pending"


def test_claude_failing_while_reading_for_a_picked_order_shows_an_error(processed_store, open_page, fake_claude):
    pick = pending(processed_store, "pick_order")[0]
    open_order = next(row for row in processed_store.read("Orders") if row["status"] == "Spec in progress")
    fake_claude.answers[ExtractResult] = AIError("Can't reach Claude: check the internet connection")
    app = open_page(processed_store, INBOX_PAGE).run()

    app.selectbox(key=f"order_for_{pick['suggestion_id']}").set_value(open_order["order_id"]).run()
    app.button(key=f"approve_{pick['suggestion_id']}").click().run()

    assert not app.exception
    assert any("Can't reach Claude" in error.value for error in app.error)
    assert suggestion_by_id(processed_store, pick["suggestion_id"])["state"] == "pending"


def test_urgent_message_with_nothing_to_approve_shows_with_its_drafted_reply(make_store, open_page, fake_claude):
    store = urgent_order_store(make_store)
    fake_claude.answers[ExtractResult] = URGENT_EXTRACT
    process_new_messages(store)  # the real pipeline, with the pretend Claude
    assert not pending(store)  # nothing to approve...

    app = open_page(store, INBOX_PAGE).run()

    assert not app.exception
    assert "Urgent, nothing to approve" in [header.value for header in app.subheader]
    assert any("Fitter booked for Friday" in error.value for error in app.error)
    assert any(element.value == DRAFT.body for element in app.text)  # the reply Claude drafted
