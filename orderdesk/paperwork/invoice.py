"""Quotes and invoices. Every figure comes from `build_quote`, never typed, never AI."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from orderdesk.config import today
from orderdesk.paperwork.pdf import line, line_height, money, new_pdf, safe_text, to_bytes, wrapped_height
from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.pricing import Quote, build_quote, check_invoice_allowed
from orderdesk.schema import item_sort_key
from orderdesk.store.base import RowNotFound, Store

ZERO = Decimal("0.00")
DESCRIPTION_WIDTH = 130  # mm; the amount column takes the rest of the page


class InvoiceChanged(Exception):
    """The order no longer adds up to the invoice already issued for it."""

    def __init__(self, invoice_no: str, stored_total: Decimal, current_total: Decimal) -> None:
        self.invoice_no = invoice_no
        self.stored_total = stored_total
        self.current_total = current_total
        super().__init__(
            f"The order has changed since invoice {invoice_no} was issued "
            f"(invoice total {stored_total}, order now {current_total}). "
            "A person must decide: issue a new invoice or correct the order.")


@dataclass
class InvoiceResult:
    invoice_no: str
    quote: Quote
    deposit_applied: Decimal
    balance_due: Decimal
    pdf: bytes


def _load_order(store: Store, order_id: str) -> "tuple[dict, dict, list[dict], list[dict]]":
    """The order, its customer, its items (in item order) and its adjustments."""
    order = next((row for row in store.read("Orders") if row["order_id"] == order_id), None)
    if order is None:
        raise RowNotFound(f"Order {order_id} not found")
    customer = next((row for row in store.read("Customers") if row["customer_id"] == order["customer_id"]), {})
    items = sorted((row for row in store.read("OrderItems") if row["order_id"] == order_id), key=item_sort_key)
    adjustments = [row for row in store.read("OrderAdjustments") if row["order_id"] == order_id]
    return order, customer, items, adjustments


def _quote_for(store: Store, order, items, adjustments) -> Quote:
    return build_quote(order, items, adjustments, Catalogue.from_rows(store.read("Catalogue")))


def _money_value(amount: Decimal) -> float:
    """What we write to the Sheet: a plain number with 2 decimal places."""
    return round(float(amount), 2)


def calculate_and_save_quote(store: Store, order_id: str, expected_total: float | None) -> Quote:
    """Work out the quote and store its total on the order.

    `expected_total` is the total the person saw on the page (None if there was none).
    If the Sheet now holds something else, someone changed it meanwhile, so the
    store raises StaleWrite and their change wins.
    `IncompleteSpec` and `NeedsBespokePrice` are left to propagate: the page shows them.
    """
    order, _customer, items, adjustments = _load_order(store, order_id)
    quote = _quote_for(store, order, items, adjustments)
    store.update("Orders", {"order_id": order_id},
                 {"quote_total_inc_vat": _money_value(quote.total)},
                 expect={"quote_total_inc_vat": expected_total})
    return quote


def _lines_table(pdf, quote: Quote) -> None:
    """One row per quote line: the description wraps in its column, the amount sits on its first line."""
    height = line_height(10)
    pdf.set_font("Helvetica", "", 10)
    for quote_line in quote.lines:
        text = safe_text(quote_line.description)
        if pdf.will_page_break(wrapped_height(pdf, text, DESCRIPTION_WIDTH)):
            pdf.add_page()
            pdf.set_font("Helvetica", "", 10)
        top, left = pdf.get_y(), pdf.l_margin
        pdf.multi_cell(DESCRIPTION_WIDTH, height, text, new_x="LEFT", new_y="NEXT")
        bottom = pdf.get_y()
        pdf.set_xy(left + DESCRIPTION_WIDTH, top)
        pdf.cell(0, height, money(quote_line.amount_ex_vat), align="R")
        pdf.set_y(bottom)
    pdf.ln(2)


def _total_row(pdf, label: str, amount, bold: bool = False) -> None:
    pdf.set_font("Helvetica", "B" if bold else "", 10)
    pdf.cell(130, 6, label)
    pdf.cell(0, 6, money(amount), align="R", new_x="LMARGIN", new_y="NEXT")


def quote_pdf(order: dict, customer: dict, quote: Quote) -> bytes:
    """A quote to send the customer: lines, VAT and total."""
    pdf = new_pdf(f"Quote for order {order['order_id']}")
    line(pdf, f"Customer: {customer.get('name') or '-'}")
    pdf.ln(3)
    _lines_table(pdf, quote)
    _total_row(pdf, "Net", quote.net)
    _total_row(pdf, "VAT at 20%", quote.vat)
    _total_row(pdf, "Total", quote.total, bold=True)
    return to_bytes(pdf)


def invoice_pdf(order: dict, customer: dict, quote: Quote, invoice_no: str,
                issued: date, deposit: Decimal) -> bytes:
    """An invoice: the quote lines, then deposit paid and balance due."""
    pdf = new_pdf(f"Invoice {invoice_no}")
    line(pdf, f"Order: {order['order_id']}   Issued: {issued.isoformat()}")
    line(pdf, f"Customer: {customer.get('name') or '-'}")
    pdf.ln(3)
    _lines_table(pdf, quote)
    _total_row(pdf, "Net", quote.net)
    _total_row(pdf, "VAT at 20%", quote.vat)
    _total_row(pdf, "Total", quote.total, bold=True)
    _total_row(pdf, "Deposit paid", deposit)
    _total_row(pdf, "Balance due", max(quote.total - deposit, ZERO), bold=True)
    pdf.ln(6)
    line(pdf, "Payment within 14 days.")
    line(pdf, "Bank details on request.")
    return to_bytes(pdf)


def _check_unchanged(existing: dict, quote: Quote) -> None:
    """Refuse to redraw an invoice whose figures no longer match the order."""
    pairs = [(existing["net"], quote.net), (existing["vat"], quote.vat), (existing["total"], quote.total)]
    if any(Decimal(str(stored or 0)).quantize(ZERO) != current for stored, current in pairs):
        raise InvoiceChanged(existing["invoice_no"], Decimal(str(existing["total"] or 0)).quantize(ZERO), quote.total)


def create_invoice(store: Store, order_id: str) -> InvoiceResult:
    """Invoice an order once. A second call redraws the PDF and changes nothing else.

    The quote is rebuilt from the rules here, so the invoice lines and the
    stored total always come from the same calculation.
    """
    order, customer, items, adjustments = _load_order(store, order_id)
    quote = _quote_for(store, order, items, adjustments)
    check_invoice_allowed(order, quote)  # raises QuoteMismatch before anything is written

    existing = next((row for row in store.read("Invoices") if row["order_id"] == order_id), None)
    if existing:
        invoice_no = existing["invoice_no"]
        _check_unchanged(existing, quote)
        issued = date.fromisoformat(existing["issued"])
        deposit = Decimal(str(existing["deposit_applied"] or 0))
    else:
        issued = today()
        invoice_no = store.next_id("Invoices", "invoice_no", f"INV-{issued.year}-", 4)
        deposit = Decimal(str(order["deposit_paid"] or 0))  # blank deposit means 0
        balance = max(quote.total - deposit, ZERO)
        # Only a delivered order is invoiced: invoicing one still in the workshop would
        # take it off the delivery plan. The status goes first, so a refusal (StaleWrite)
        # leaves no invoice row behind.
        store.update("Orders", {"order_id": order_id}, {"status": "Invoiced"}, expect={"status": "Delivered"})
        store.append("Invoices", [{
            "invoice_no": invoice_no, "order_id": order_id, "issued": issued.isoformat(),
            "net": _money_value(quote.net), "vat": _money_value(quote.vat),
            "total": _money_value(quote.total), "deposit_applied": _money_value(deposit),
            "balance_due": _money_value(balance), "paid": "no"}])

    balance = max(quote.total - deposit, ZERO)
    pdf = invoice_pdf(order, customer, quote, invoice_no, issued, deposit)
    return InvoiceResult(invoice_no, quote, deposit, balance, pdf)
