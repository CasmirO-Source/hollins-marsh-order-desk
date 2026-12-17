"""The Today dashboard: what needs doing, at a glance."""

from common import greeting, money, status_badge

from orderdesk.ai.schemas import ExtractResult
from orderdesk.pipeline import process_new_messages
from tests.app.conftest import URGENT_EXTRACT, urgent_order_store

METRIC_LABELS = {"Suggestions awaiting approval", "Waiting on customers", "Ready to quote",
                 "Deliveries this week", "Unpaid invoices"}

# An item with every required detail filled in (handles are optional).
COMPLETE_ITEM = {"product": "Vanity unit", "width_mm": 600, "depth_mm": 450, "height_mm": 850,
                 "paint_colour": "Hague Green", "stone_top": "Carrara", "basin": "Oval", "taps": "Mono", "waste": "Click"}


def order(order_id: str, status: str, **fields) -> dict:
    return {"order_id": order_id, "customer_id": "C-0001", "created": "2026-12-01", "status": status, **fields}


def item(order_id: str, item_no: int = 1, **fields) -> dict:
    return {**COMPLETE_ITEM, "order_id": order_id, "item_no": item_no, **fields}


def metric_values(app) -> dict:
    return {metric.label: metric.value for metric in app.metric}


def all_text(app) -> str:
    """Everything the page wrote as markdown, captions or link labels, in one string to search.

    Link labels count because order IDs become links once the Orders page exists.
    """
    return "\n".join(element.value for element in [*app.markdown, *app.caption, *app.page_link])


def test_greeting_depends_on_the_time_of_day():
    assert greeting("Priya", 0) == "Good morning, Priya"
    assert greeting("Priya", 11) == "Good morning, Priya"
    assert greeting("Priya", 12) == "Good afternoon, Priya"
    assert greeting("Priya", 17) == "Good afternoon, Priya"
    assert greeting("Priya", 18) == "Good evening, Priya"


def test_money_is_pounds_with_commas_and_pence():
    assert money(1234.5) == "£1,234.50"
    assert money(0) == "£0.00"
    assert money(None) == "£0.00"
    assert money(-20) == "-£20.00"


def test_status_badge_names_the_status():
    assert "Awaiting customer" in status_badge("Awaiting customer")
    assert "Something odd" in status_badge("Something odd")  # a hand-typed status still shows
    typed = status_badge("On hold] [call](http://x)")  # a "]" would end the badge early
    assert "\\]" in typed and "](http" not in typed


def test_today_on_the_demo_data_shows_every_metric(seeded_store, open_page):
    app = open_page(seeded_store).run()

    assert not app.exception
    assert set(metric_values(app)) == METRIC_LABELS
    assert app.title[0].value.startswith("Good")
    assert app.title[0].value.endswith(", Priya")


def test_today_with_an_empty_sheet_shows_empty_states(empty_store, open_page):
    app = open_page(empty_store).run()

    assert not app.exception
    assert metric_values(app)["Suggestions awaiting approval"] == "0"
    text = all_text(app)
    assert "Nothing urgent right now." in text
    assert "No orders are waiting on customers." in text
    assert "No orders are ready to quote." in text


def test_ready_to_quote_needs_complete_items_an_open_spec_status_and_no_quote(make_store, open_page):
    store = make_store(
        Customers=[{"customer_id": "C-0001", "name": "Jo Fletcher"}],
        Orders=[
            order("HM-1001", "Spec in progress"),  # ready
            order("HM-1002", "Awaiting customer", quote_total_inc_vat=2400),  # already quoted
            order("HM-1003", "Enquiry"),  # no items yet
            order("HM-1004", "In production"),  # past the spec stage
            order("HM-1005", "Spec in progress"),  # paint still missing
        ],
        OrderItems=[item("HM-1001"), item("HM-1002"), item("HM-1004"), item("HM-1005", paint_colour="")],
    )
    app = open_page(store).run()

    assert not app.exception
    assert metric_values(app)["Ready to quote"] == "1"
    assert "HM-1001" in all_text(app)


def test_waiting_on_customers_counts_days_since_their_last_message(make_store, open_page):
    store = make_store(
        Customers=[{"customer_id": "C-0001", "name": "Jo Fletcher"}],
        Orders=[order("HM-1001", "Awaiting customer"), order("HM-1002", "Awaiting customer", created="2026-12-12")],
        Inbox=[{"message_id": "M-00001", "received_at": "2026-12-10 09:00", "channel": "email", "sender": "jo@example.com",
                "body": "Thinking about colours", "processed": "yes", "matched_order_id": "HM-1001"}],
    )
    app = open_page(store).run()  # today is 2026-12-16

    assert metric_values(app)["Waiting on customers"] == "2"
    assert "Oldest: 6 days" in all_text(app)


def test_unpaid_invoices_and_this_weeks_deliveries(make_store, open_page):
    store = make_store(
        Invoices=[{"invoice_no": "INV-2026-0001", "order_id": "HM-1001", "balance_due": 100, "paid": "yes"},
                  {"invoice_no": "INV-2026-0002", "order_id": "HM-1002", "balance_due": 1250.5, "paid": "no"}],
        Deliveries=[{"plan_week": "2026-W51", "day": "Mon", "van_id": "V1", "stop_no": 1, "order_id": "HM-1003"},
                    {"plan_week": "2026-W51", "day": "Tue", "van_id": "V1", "stop_no": 1, "order_id": "HM-1004"},
                    {"plan_week": "2027-W01", "day": "Mon", "van_id": "V1", "stop_no": 1, "order_id": "HM-1005"}],
    )
    app = open_page(store).run()  # 2026-12-16 is in week 2026-W51

    values = metric_values(app)
    assert values["Unpaid invoices"] == "£1,250.50"
    assert values["Deliveries this week"] == "2"


def test_urgent_messages_come_first_with_sender_and_reason(make_store, open_page):
    store = make_store(
        Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 08:05", "channel": "whatsapp", "sender": "+44 7700 900101",
                "sender_name": "Hannah Whitlock", "body": "Water everywhere!", "processed": "yes",
                "note": "URGENT: Leak under the new vanity unit"}],
        Suggestions=[{"suggestion_id": "S-00001", "message_id": "M-00001", "type": "not_an_order", "state": "pending"}],
    )
    app = open_page(store).run()

    text = all_text(app)
    assert "Hannah Whitlock" in text
    assert "Leak under the new vanity unit" in text
    assert "Nothing urgent right now." not in text


def test_reviewer_choice_is_kept_when_changing_page(empty_store, open_page):
    app = open_page(empty_store).run()

    app.sidebar.selectbox[0].select("Sam").run()
    assert app.title[0].value.endswith(", Sam")
    app.switch_page("pages/1_Inbox.py").run()

    assert app.sidebar.selectbox[0].value == "Sam"


def test_urgent_message_with_nothing_to_approve_is_on_today(make_store, open_page, fake_claude):
    store = urgent_order_store(make_store)
    fake_claude.answers[ExtractResult] = URGENT_EXTRACT
    process_new_messages(store)  # the real pipeline writes the "URGENT: " note

    app = open_page(store).run()

    text = all_text(app)
    assert "Jo Fletcher" in text
    assert "Fitter booked for Friday" in text


def test_urgent_messages_older_than_a_week_drop_off_today(make_store, open_page):
    store = make_store(Inbox=[{"message_id": "M-00001", "received_at": "2026-12-08 09:00", "channel": "email",
                               "sender": "jo@example.com", "sender_name": "Jo Fletcher", "body": "Help",
                               "processed": "yes", "note": "URGENT: Old problem"}])
    app = open_page(store).run()  # today is 2026-12-16: 8 days later

    assert "Nothing urgent right now." in all_text(app)


def test_sender_names_are_shown_without_markdown(make_store, open_page):
    store = make_store(Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 09:00", "channel": "email",
                               "sender": "x@example.com", "sender_name": "**Boss** [click](http://example.com)",
                               "body": "Help", "processed": "yes", "note": "URGENT: Leak"}])
    app = open_page(store).run()

    assert any(element.value.startswith("**\\*\\*Boss\\*\\* \\[click\\]") for element in app.markdown)
