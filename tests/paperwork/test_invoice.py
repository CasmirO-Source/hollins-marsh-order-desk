from datetime import date
from decimal import Decimal

import pytest

from orderdesk.paperwork.invoice import calculate_and_save_quote, create_invoice, invoice_pdf
from orderdesk.rules.pricing import IncompleteSpec, QuoteMismatch
from orderdesk.store.local import LocalStore


def _cat(category, name, code, price, band=None):
    return {"category": category, "name": name, "code": code, "price_ex_vat": price,
            "weight_kg": 10, "width_band_max_mm": band, "notes": ""}


ITEM = {"order_id": "HM-1001", "item_no": 1, "product": "Vanity unit", "width_mm": 1000,
        "depth_mm": 450, "height_mm": 850, "paint_colour": "Hague Green", "stone_top": "Carrara",
        "basin": "Oval", "taps": "Bridge", "waste": "Pop-up"}
# 1000 + 120 + 400 + 220 + 95 + 30 + 130 delivery = 1995 net, VAT 399.00, total 2394.00
TOTAL = 2394.00


def _order(order_id, **changes):
    row = {"order_id": order_id, "customer_id": "C-0001", "status": "Delivered", "fitting": "no",
           "delivery_postcode": "KT1 2AB"}
    row.update(changes)
    return row


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("ORDERDESK_TODAY", "2026-12-17")
    s = LocalStore(tmp_path / "t.xlsx")
    s.ensure_tabs()
    s.append("Catalogue", [
        _cat("product", "Vanity unit", "VU-1200", 1000, 1200), _cat("paint", "Hague Green", "PA-HG", 120),
        _cat("stone", "Carrara", "ST-CA", 400), _cat("basin", "Oval", "BA-OV", 220),
        _cat("taps", "Bridge", "TA-BR", 95), _cat("waste", "Pop-up", "WA-PU", 30),
        _cat("service", "Delivery", "SV-DEL", 130), _cat("service", "Fitting", "SV-FIT", 350)])
    s.append("Customers", [{"customer_id": "C-0001", "name": "Hannah Whitlock"}])
    s.append("Orders", [_order("HM-1001", deposit_paid=1000)])
    s.append("OrderItems", [ITEM])
    return s


def _order_row(store, order_id="HM-1001"):
    return next(r for r in store.read("Orders") if r["order_id"] == order_id)


def test_calculate_and_save_quote_writes_total(store):
    quote = calculate_and_save_quote(store, "HM-1001", expected_total=None)  # the page showed no total yet
    assert quote.total == Decimal("2394.00")
    assert _order_row(store)["quote_total_inc_vat"] == TOTAL


def test_calculate_again_when_a_total_already_exists(store):
    calculate_and_save_quote(store, "HM-1001", expected_total=None)
    store.append("OrderAdjustments", [{"adjustment_id": "A-0001", "order_id": "HM-1001",
                                       "description": "Cut-out", "amount_ex_vat": 100}])
    quote = calculate_and_save_quote(store, "HM-1001", expected_total=TOTAL)  # must not trip over the stored float
    assert quote.total == Decimal("2514.00")
    assert _order_row(store)["quote_total_inc_vat"] == 2514.00


def test_incomplete_spec_propagates(store):
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"basin": ""})
    with pytest.raises(IncompleteSpec):
        calculate_and_save_quote(store, "HM-1001", expected_total=None)


def test_quote_is_not_saved_over_a_total_changed_since_the_page_showed_it(store):
    """The page passes the total it showed. If someone typed a new total in the
    Sheet since then, their change wins and nothing is written."""
    from orderdesk.store.base import StaleWrite
    store.update("Orders", {"order_id": "HM-1001"}, {"quote_total_inc_vat": 2500})  # typed by hand meanwhile
    with pytest.raises(StaleWrite):
        calculate_and_save_quote(store, "HM-1001", expected_total=None)
    assert _order_row(store)["quote_total_inc_vat"] == 2500


def test_items_load_in_number_order_with_a_blank_number_last(store):
    """A row typed by hand with no item number must not crash the sort (it used to compare None with 1)."""
    from orderdesk.paperwork.invoice import _load_order
    store.append("OrderItems", [dict(ITEM, item_no=None), dict(ITEM, item_no=3), dict(ITEM, item_no=2)])
    _order, _customer, items, _adjustments = _load_order(store, "HM-1001")
    assert [item["item_no"] for item in items] == [1, 2, 3, None]


def test_invoice_numbers_and_row(store):
    store.append("Orders", [_order("HM-1002", deposit_paid=0)])
    store.append("OrderItems", [dict(ITEM, order_id="HM-1002")])
    first = create_invoice(store, "HM-1001")
    second = create_invoice(store, "HM-1002")
    assert (first.invoice_no, second.invoice_no) == ("INV-2026-0001", "INV-2026-0002")
    rows = store.read("Invoices")
    assert rows[0]["total"] == TOTAL and rows[0]["deposit_applied"] == 1000.0
    assert rows[0]["balance_due"] == 1394.0 and rows[0]["paid"] == "no"
    assert rows[0]["issued"] == "2026-12-17"
    assert first.balance_due == Decimal("1394.00") and first.pdf.startswith(b"%PDF")
    assert _order_row(store)["status"] == "Invoiced"


def test_second_call_reuses_invoice_and_leaves_status(store):
    first = create_invoice(store, "HM-1001")
    store.update("Orders", {"order_id": "HM-1001"}, {"status": "Paid"})
    again = create_invoice(store, "HM-1001")
    assert again.invoice_no == first.invoice_no and again.pdf.startswith(b"%PDF")
    assert len(store.read("Invoices")) == 1
    assert _order_row(store)["status"] == "Paid"


def test_mismatch_propagates_and_writes_nothing(store):
    store.update("Orders", {"order_id": "HM-1001"}, {"quote_total_inc_vat": 2000})
    with pytest.raises(QuoteMismatch):
        create_invoice(store, "HM-1001")
    assert store.read("Invoices") == []
    assert _order_row(store)["status"] == "Delivered"


def test_only_a_delivered_order_gets_a_new_invoice(store):
    """Checked by the rules as well as the page: invoicing an order still in the
    workshop would quietly take it off the delivery plan."""
    from orderdesk.store.base import StaleWrite
    store.update("Orders", {"order_id": "HM-1001"}, {"status": "In production"})
    with pytest.raises(StaleWrite) as caught:
        create_invoice(store, "HM-1001")
    assert caught.value.actual == "In production"
    assert store.read("Invoices") == []  # the status is checked before the invoice row is added
    assert _order_row(store)["status"] == "In production"


def test_balance_never_below_zero_and_blank_deposit_is_zero(store):
    store.update("Orders", {"order_id": "HM-1001"}, {"deposit_paid": 5000})
    assert create_invoice(store, "HM-1001").balance_due == Decimal("0.00")
    store.append("Orders", [_order("HM-1002")])
    store.append("OrderItems", [dict(ITEM, order_id="HM-1002")])
    assert create_invoice(store, "HM-1002").balance_due == Decimal("2394.00")


def test_invoice_year_restarts(store, monkeypatch):
    create_invoice(store, "HM-1001")
    monkeypatch.setenv("ORDERDESK_TODAY", "2027-01-05")
    store.append("Orders", [_order("HM-1002")])
    store.append("OrderItems", [dict(ITEM, order_id="HM-1002")])
    assert create_invoice(store, "HM-1002").invoice_no == "INV-2027-0001"


def test_invoice_pdf_text_survives_awkward_characters():
    from orderdesk.rules.pricing import Quote, QuoteLine
    quote = Quote([QuoteLine("Cut-out — ‘pipes’", Decimal("100"))],
                  Decimal("100.00"), Decimal("20.00"), Decimal("120.00"))
    pdf = invoice_pdf({"order_id": "HM-1"}, {"name": "A B"}, quote, "INV-2026-0001",
                      date(2026, 12, 17), Decimal("0"))
    assert b"Payment within 14 days" in pdf and b"Bank details on request" in pdf


def _add_adjustment(store):
    store.append("OrderAdjustments", [{"adjustment_id": "A-0001", "order_id": "HM-1001",
                                       "description": "Cut-out", "amount_ex_vat": 100}])


def test_changed_order_refuses_to_redraw_after_recalculation(store):
    from orderdesk.paperwork.invoice import InvoiceChanged
    create_invoice(store, "HM-1001")
    _add_adjustment(store)
    calculate_and_save_quote(store, "HM-1001", expected_total=None)  # the Sheet total now agrees with the new price
    with pytest.raises(InvoiceChanged) as error:
        create_invoice(store, "HM-1001")
    assert error.value.invoice_no == "INV-2026-0001"
    assert (error.value.stored_total, error.value.current_total) == (Decimal("2394.00"), Decimal("2514.00"))
    assert "changed since the invoice" in str(error.value) or "has changed since invoice" in str(error.value)


def test_changed_order_with_blank_total_also_refuses(store):
    from orderdesk.paperwork.invoice import InvoiceChanged
    create_invoice(store, "HM-1001")
    _add_adjustment(store)  # order total cell is blank, so the mismatch check cannot catch this
    with pytest.raises(InvoiceChanged):
        create_invoice(store, "HM-1001")


def test_unknown_order_is_a_clear_error(store):
    from orderdesk.store.base import RowNotFound
    with pytest.raises(RowNotFound):
        create_invoice(store, "HM-9999")


def test_quote_pdf_shows_total(store):
    from orderdesk.paperwork.invoice import quote_pdf
    from orderdesk.rules.pricing import Quote, QuoteLine
    quote = Quote([QuoteLine("Delivery", Decimal("100"))], Decimal("100.00"), Decimal("20.00"), Decimal("120.00"))
    pdf = quote_pdf({"order_id": "HM-1"}, {"name": "A B"}, quote)
    assert pdf.startswith(b"%PDF") and b"120.00" in pdf


def test_long_descriptions_wrap_without_crashing():
    from orderdesk.rules.pricing import Quote, QuoteLine
    quote = Quote([QuoteLine("word " * 80, Decimal("100")), QuoteLine("x" * 200, Decimal("5"))],
                  Decimal("105.00"), Decimal("21.00"), Decimal("126.00"))
    pdf = invoice_pdf({"order_id": "HM-1"}, {"name": "A B"}, quote, "INV-2026-0001", date(2026, 12, 17), Decimal("0"))
    assert pdf.startswith(b"%PDF") and b"126.00" in pdf
