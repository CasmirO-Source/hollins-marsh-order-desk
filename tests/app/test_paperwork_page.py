"""Paperwork: job cards and invoices on request, and the paid ticks. Nothing is written until a button is clicked."""

import shutil
from decimal import Decimal, InvalidOperation

import pytest

from back_office import can_invoice, explain, paid_key, recent_invoices
from orderdesk.paperwork.invoice import InvoiceChanged
from orderdesk.rules.pricing import IncompleteSpec, NeedsBespokePrice, QuoteMismatch
from orderdesk.schema import item_sort_key
from orderdesk.store import LocalStore, RowNotFound, StaleWrite

PAPERWORK_PAGE = "pages/3_Paperwork.py"
FIX = "add an adjustment or recalculate the quote on the Orders page"


def open_paperwork(store, open_page):
    return open_page(store, PAPERWORK_PAGE).run()


def choose(app, order_id: str):
    return app.selectbox(key="paperwork_order").select(order_id).run()


def make_invoice(app):
    return app.button(key="make_invoice").click().run()


def invoices_for(store, order_id: str) -> list[dict]:
    return [row for row in store.read("Invoices") if row["order_id"] == order_id]


def invoice(store, invoice_no: str) -> dict:
    return next(row for row in store.read("Invoices") if row["invoice_no"] == invoice_no)


def status_of(store, order_id: str) -> str:
    return next(row["status"] for row in store.read("Orders") if row["order_id"] == order_id)


def download_labels(app) -> list[str]:
    return [button.label for button in app.download_button]


# --- Plain messages for every problem, tested directly ---------------------------------------

def test_quote_mismatch_message_names_the_order_both_totals_and_the_fix():
    text = explain(QuoteMismatch(Decimal("6886.0"), Decimal("6846.00")), "HM-1015")

    assert "HM-1015" in text
    assert "£6,886.00" in text
    assert "£6,846.00" in text
    assert "£40.00" in text
    assert FIX in text
    assert "Nothing has been written" in text


def test_other_problems_are_explained_in_plain_words():
    missing = explain(IncompleteSpec({2: ["paint_colour", "basin"]}), "HM-1001")
    assert "HM-1001" in missing and "item 2: paint colour, basin" in missing

    bespoke = explain(NeedsBespokePrice(1), "HM-1001")
    assert "item 1" in bespoke and "1800 mm" in bespoke

    changed = explain(InvoiceChanged("INV-2026-0001", Decimal("100.00"), Decimal("120.00")), "HM-1006")
    assert "INV-2026-0001" in changed and "£100.00" in changed and "£120.00" in changed

    assert "no longer in the Sheet" in explain(RowNotFound("Order HM-1001 not found"), "HM-1001")

    stale = explain(StaleWrite("paid", "no", "yes"), "INV-2026-0009")
    assert "INV-2026-0009" in stale and "paid" in stale and "yes" in stale

    typo = explain(ValueError("Item 1: product 'Vanity Unti' is not in the catalogue"), "HM-1001")
    assert "Vanity Unti" in typo and "correct it in the Sheet" in typo

    assert "isn't a plain number" in explain(InvalidOperation(), "HM-1001")


def test_sheet_text_inside_a_message_is_escaped_so_markdown_leaves_it_alone():
    typo = explain(ValueError("Item 1: product '**Vanity** [unit](http://x)' is not in the catalogue"), "HM-1001")
    assert "**Vanity**" not in typo and "\\*\\*Vanity\\*\\*" in typo

    stale = explain(StaleWrite("paid", "no", "*yes*"), "INV-2026-0009")
    assert "\\*yes\\*" in stale


def test_an_invoice_needs_a_delivered_order_or_an_existing_invoice():
    assert can_invoice({"order_id": "HM-1034", "status": "Delivered"}, set())
    assert can_invoice({"order_id": "HM-1019", "status": "Invoiced"}, set())
    assert can_invoice({"order_id": "HM-1006", "status": "Paid"}, set())
    assert not can_invoice({"order_id": "HM-1017", "status": "Ready for delivery"}, set())
    assert not can_invoice({"order_id": "HM-1001", "status": "Spec in progress"}, set())
    assert can_invoice({"order_id": "HM-1017", "status": "Ready for delivery"}, {"HM-1017"})  # redraw only


def test_items_with_a_blank_number_sort_last_instead_of_crashing():
    items = [{"item_no": None}, {"item_no": 2}, {"item_no": 1}, {"item_no": "2a"}]

    assert [item["item_no"] for item in sorted(items, key=item_sort_key)] == [1, 2, None, "2a"]


def test_recent_invoices_are_newest_first_and_capped():
    rows = [{"invoice_no": f"INV-2026-{n:04d}", "issued": f"2026-11-{n:02d}"} for n in range(1, 26)]

    recent = recent_invoices(rows, count=20)

    assert len(recent) == 20
    assert recent[0]["invoice_no"] == "INV-2026-0025"


def test_the_paid_tick_starts_again_when_the_sheet_changes():
    """The Sheet's value is part of the tick's key, so a refreshed Sheet never shows an old tick."""
    unpaid, paid = {"invoice_no": "INV-2026-0009", "paid": "no"}, {"invoice_no": "INV-2026-0009", "paid": "yes"}
    assert paid_key(unpaid) != paid_key(paid)


# --- The page --------------------------------------------------------------------------------

def test_page_renders_on_the_demo_data_and_writes_nothing(seeded_store, open_page):
    before = (seeded_store.read("Invoices"), seeded_store.read("Orders"))

    app = choose(open_paperwork(seeded_store, open_page), "HM-1034")

    assert not app.exception
    assert "Job card (PDF)" in download_labels(app)
    assert (seeded_store.read("Invoices"), seeded_store.read("Orders")) == before


@pytest.mark.parametrize("order_id, sheet_total, calculated", [("HM-1015", "£6,886.00", "£6,846.00"),
                                                                ("HM-1016", "£5,184.40", "£5,144.40")])
def test_invoice_is_refused_when_the_sheet_total_disagrees(seeded_store, open_page, order_id, sheet_total, calculated):
    app = make_invoice(choose(open_paperwork(seeded_store, open_page), order_id))

    assert not app.exception
    message = app.error[0].value
    assert order_id in message
    assert sheet_total in message
    assert calculated in message
    assert FIX in message
    assert invoices_for(seeded_store, order_id) == []
    assert status_of(seeded_store, order_id) == "Delivered"
    assert not any(label.startswith("Download INV") for label in download_labels(app))


def test_incomplete_order_is_refused_with_the_missing_details(make_store, open_page):
    store = make_store(
        Customers=[{"customer_id": "C-0001", "name": "Jo Fletcher"}],
        Orders=[{"order_id": "HM-1001", "customer_id": "C-0001", "status": "Delivered"}],  # a hand-edited Sheet
        OrderItems=[{"order_id": "HM-1001", "item_no": 1, "product": "Vanity unit", "width_mm": 600, "depth_mm": 450,
                     "height_mm": 850, "paint_colour": "", "stone_top": "Carrara", "basin": "Oval", "taps": "Mono",
                     "waste": "Click"}],
    )

    app = make_invoice(choose(open_paperwork(store, open_page), "HM-1001"))

    assert not app.exception
    assert "item 1: paint colour" in app.error[0].value
    assert store.read("Invoices") == []


def test_invoice_button_is_on_for_a_delivered_order(seeded_store, open_page):
    app = choose(open_paperwork(seeded_store, open_page), "HM-1034")  # Delivered, not yet invoiced

    assert not app.button(key="make_invoice").disabled
    assert "Invoices are made once the order is delivered." not in [caption.value for caption in app.caption]


def test_invoice_button_is_off_until_the_order_is_delivered(seeded_store, open_page):
    before = (seeded_store.read("Invoices"), seeded_store.read("Orders"))
    app = choose(open_paperwork(seeded_store, open_page), "HM-1017")  # Ready for delivery, in the demo week

    assert app.button(key="make_invoice").disabled
    assert "Invoices are made once the order is delivered." in [caption.value for caption in app.caption]
    app.run()  # the button can't be clicked (AppTest refuses, as a browser does); a rerun writes nothing either
    assert not app.exception
    assert (seeded_store.read("Invoices"), seeded_store.read("Orders")) == before
    assert status_of(seeded_store, "HM-1017") == "Ready for delivery"


def test_invoice_is_created_on_click_and_offered_for_download(seeded_store, open_page):
    app = make_invoice(choose(open_paperwork(seeded_store, open_page), "HM-1034"))

    assert not app.exception
    rows = invoices_for(seeded_store, "HM-1034")
    assert [row["invoice_no"] for row in rows] == ["INV-2026-0018"]
    assert status_of(seeded_store, "HM-1034") == "Invoiced"
    assert "Download INV-2026-0018 (PDF)" in download_labels(app)
    assert "INV-2026-0018" in app.success[0].value


def test_an_order_whose_status_changes_as_the_invoice_is_made_is_not_invoiced(seeded_store, open_page, monkeypatch):
    app = choose(open_paperwork(seeded_store, open_page), "HM-1034")  # Delivered
    real_update = seeded_store.update

    def someone_types_first(tab, key, changes, expect=None):
        """Someone sets the status by hand in the moment between the page's read and our write."""
        if changes == {"status": "Invoiced"}:
            real_update("Orders", key, {"status": "In production"})
        return real_update(tab, key, changes, expect)

    monkeypatch.setattr(seeded_store, "update", someone_types_first)
    make_invoice(app)

    assert not app.exception
    assert "someone changed 'status' in the Sheet" in app.error[0].value
    assert invoices_for(seeded_store, "HM-1034") == []
    assert status_of(seeded_store, "HM-1034") == "In production"


def test_an_existing_invoice_is_drawn_again_without_a_new_row(seeded_store, open_page):
    before = len(seeded_store.read("Invoices"))

    app = make_invoice(choose(open_paperwork(seeded_store, open_page), "HM-1006"))

    assert not app.exception
    assert len(seeded_store.read("Invoices")) == before
    assert status_of(seeded_store, "HM-1006") == "Paid"
    assert "Download INV-2026-0001 (PDF)" in download_labels(app)


def test_ticking_paid_and_saving_records_the_date(seeded_store, open_page):
    app = open_paperwork(seeded_store, open_page)

    app.toggle(key="paid_INV-2026-0009_no").set_value(True)
    app.button(key="save_paid").click().run()

    assert not app.exception
    row = invoice(seeded_store, "INV-2026-0009")
    assert (row["paid"], row["paid_date"]) == ("yes", "2026-12-16")
    assert status_of(seeded_store, "HM-1032") == "Paid"  # the order moves on with its invoice
    assert [toast.value for toast in app.toast] == ["Saved: INV-2026-0009 (HM-1032)."]


def test_unticking_paid_clears_the_date(seeded_store, open_page):
    app = open_paperwork(seeded_store, open_page)

    app.toggle(key="paid_INV-2026-0015_yes").set_value(False)
    app.button(key="save_paid").click().run()

    row = invoice(seeded_store, "INV-2026-0015")
    assert (row["paid"], row["paid_date"]) == ("no", "")
    assert status_of(seeded_store, "HM-1023") == "Invoiced"


def test_a_hand_set_order_status_is_left_alone_when_the_paid_tick_is_saved(seeded_store, open_page):
    seeded_store.update("Orders", {"order_id": "HM-1032"}, {"status": "Delivered"})  # someone's own choice
    app = open_paperwork(seeded_store, open_page)

    app.toggle(key="paid_INV-2026-0009_no").set_value(True)
    app.button(key="save_paid").click().run()

    assert not app.exception
    assert invoice(seeded_store, "INV-2026-0009")["paid"] == "yes"
    assert status_of(seeded_store, "HM-1032") == "Delivered"


def test_a_tick_does_nothing_until_save_is_clicked(seeded_store, open_page):
    app = open_paperwork(seeded_store, open_page)

    app.toggle(key="paid_INV-2026-0009_no").set_value(True).run()

    assert invoice(seeded_store, "INV-2026-0009")["paid"] == "no"


class SomeoneTypesFirst(LocalStore):
    """A Sheet where a colleague marks the invoice paid a moment before our save reaches it."""

    def update(self, tab, key, changes, expect=None):
        if tab == "Invoices":
            super().update(tab, key, {"paid": "yes", "paid_date": "2026-12-15"})
        super().update(tab, key, changes, expect)


def test_a_paid_tick_never_overwrites_a_change_made_in_the_sheet_meanwhile(seeded_file, tmp_path, open_page):
    path = tmp_path / "colleague.xlsx"
    shutil.copy(seeded_file, path)
    store = SomeoneTypesFirst(path)
    app = open_paperwork(store, open_page)

    app.toggle(key="paid_INV-2026-0009_no").set_value(True)
    app.button(key="save_paid").click().run()

    assert not app.exception
    assert "INV-2026-0009" in app.warning[0].value
    assert invoice(store, "INV-2026-0009")["paid_date"] == "2026-12-15"  # the colleague's edit wins


def test_an_item_with_a_blank_number_still_gets_a_job_card(make_store, open_page):
    store = make_store(
        Customers=[{"customer_id": "C-0001", "name": "Jo Fletcher"}],
        Orders=[{"order_id": "HM-1001", "customer_id": "C-0001", "status": "Spec in progress"}],
        OrderItems=[{"order_id": "HM-1001", "item_no": "", "product": "Wall unit"},
                    {"order_id": "HM-1001", "item_no": 1, "product": "Vanity unit"}],
    )

    app = choose(open_paperwork(store, open_page), "HM-1001")

    assert not app.exception
    assert "Job card (PDF)" in download_labels(app)


def test_a_hand_typed_quote_total_and_status_are_shown_escaped(seeded_store, open_page):
    seeded_store.update("Orders", {"order_id": "HM-1034"},
                        {"quote_total_inc_vat": "[x](http://evil.example)", "status": "**Done**"})
    app = choose(open_paperwork(seeded_store, open_page), "HM-1034")

    assert not app.exception
    line = next(element.value for element in app.markdown if "Quote total in the Sheet" in element.value)
    assert "](http" not in line and "**Done**" not in line


def test_page_with_an_empty_sheet_shows_empty_states(empty_store, open_page):
    app = open_paperwork(empty_store, open_page)

    assert not app.exception
    shown = [element.value for element in [*app.info, *app.caption]]
    assert "No orders in the Sheet yet." in shown
    assert "No invoices yet." in shown
