"""Plain helpers for the back-office pages: Paperwork, Commissions and Deliveries.

Why a separate file: these are ordinary functions of the Sheet's rows, with no
drawing in them, so the tests can check them directly without opening a page.
"""

import csv
import io
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from common import money, plain
from orderdesk.delivery.planner import DAYS
from orderdesk.paperwork.invoice import InvoiceChanged
from orderdesk.rules.commissions import Statement
from orderdesk.rules.pricing import IncompleteSpec, NeedsBespokePrice, QuoteMismatch
from orderdesk.store.base import RowNotFound, StaleWrite

RECENT_INVOICES = 20       # the paid ticks cover the newest invoices; older ones are already settled
INVOICE_STATUSES = {"Delivered", "Invoiced", "Paid"}  # the spec's order: delivered, then invoiced, then paid
FIRST_MONTH = "2026-10"    # the first month the business ran commissions through Order Desk
DEFAULT_WEEK = "2027-W01"  # the demo week: the first week with orders ready for delivery
WEEKS_AHEAD = 8            # how many weeks the Deliveries page lets you choose from


# --- Paperwork --------------------------------------------------------------------------------

def can_invoice(order: dict, invoiced_orders: set[str]) -> bool:
    """True once the order is delivered (or later), or if it already has an invoice to draw again.

    Why: making an invoice sets the order to "Invoiced". On an order still in the
    workshop or waiting for its van, that would quietly take it off the delivery plan.
    """
    return order["status"] in INVOICE_STATUSES or order["order_id"] in invoiced_orders


def item_sort_key(item: dict) -> tuple:
    """Sort items by number. A blank (or hand-typed) item number goes last instead of crashing the sort."""
    number = item["item_no"]
    if isinstance(number, (int, float)):
        return (0, number)
    return (1, 0)


def explain(error: Exception, subject: str) -> str:
    """A short, calm sentence for each problem the paperwork rules can raise. Never a traceback.

    `subject` is what the problem is about: an order ("HM-1015") or an invoice ("INV-2026-0009").
    The result goes to st.error / st.warning, which apply Markdown, so Sheet text in it goes through plain().
    """
    if isinstance(error, QuoteMismatch):
        gap = abs(error.sheet_total - error.calculated_total)
        return (f"{subject} can't be invoiced yet. The Sheet says the quote total is {money(error.sheet_total)}, "
                f"but the pricing rules work it out as {money(error.calculated_total)} ({money(gap)} apart). "
                "To fix it, add an adjustment or recalculate the quote on the Orders page. Nothing has been written.")
    if isinstance(error, IncompleteSpec):
        missing = "; ".join(f"item {item_no}: {', '.join(field.replace('_', ' ') for field in fields)}"
                            for item_no, fields in error.missing.items())
        return f"{subject} can't be invoiced yet: some details are still missing ({missing})."
    if isinstance(error, NeedsBespokePrice):
        return (f"{subject} can't be priced by the rules: item {error.item_no} is wider than our widest "
                "standard size (1800 mm), so a person needs to price it.")
    if isinstance(error, InvoiceChanged):
        return (f"{subject} has changed since invoice {error.invoice_no} was issued: the invoice says "
                f"{money(error.stored_total)}, but the order now comes to {money(error.current_total)}. "
                "A person needs to decide whether to issue a new invoice or correct the order. "
                "Nothing has been written.")
    if isinstance(error, RowNotFound):
        return f"{subject} is no longer in the Sheet. Press 'Refresh from the Sheet' and try again."
    if isinstance(error, StaleWrite):
        return (f"{subject} was not saved: someone changed '{error.field}' in the Sheet meanwhile "
                f"(it now says '{plain(error.actual)}'), and their change wins. Check it, then try again.")
    if isinstance(error, InvalidOperation):
        return (f"{subject} can't be invoiced: one of its money cells in the Sheet (quote total, deposit or an "
                "adjustment) isn't a plain number. Please correct it in the Sheet.")
    return f"{subject} can't be invoiced: {plain(error)}. Please correct it in the Sheet."  # e.g. a misspelt product


def recent_invoices(invoices: list[dict], count: int = RECENT_INVOICES) -> list[dict]:
    """The newest invoices first (by issue date, then number)."""
    newest_first = sorted(invoices, key=lambda row: (row["issued"], row["invoice_no"]), reverse=True)
    return newest_first[:count]


def paid_key(invoice: dict) -> str:
    """The widget key for an invoice's paid tick, e.g. "paid_INV-2026-0009_no".

    Why the Sheet's value is in the key: Streamlit keeps a ticked box's state
    under its key, even if the Sheet changes underneath. With the Sheet's value
    in the key, a new value in the Sheet means a fresh tick that shows it.
    """
    return f"paid_{invoice['invoice_no']}_{invoice['paid'] or 'no'}"


# --- Commissions ------------------------------------------------------------------------------

def months_up_to(now: date, first: str = FIRST_MONTH) -> list[str]:
    """Every month from `first` to the month of `now`, as "YYYY-MM", newest first."""
    year, month = int(first[:4]), int(first[5:7])
    months = []
    while (year, month) <= (now.year, now.month):
        months.append(f"{year}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return list(reversed(months)) or [f"{now:%Y-%m}"]


def month_label(month: str) -> str:
    """"2026-11" -> "November 2026"."""
    return f"{date.fromisoformat(month + '-01'):%B %Y}"


def rate_text(rate) -> str:
    """A commission rate as a percentage: 0.1 -> "10%", 0.125 -> "12.5%"."""
    percent = Decimal(str(rate)) * 100
    return f"{percent.normalize():f}%"  # normalize() drops trailing zeros: 10.0 -> 10


def net_paid(statement: Statement) -> Decimal:
    """The net value of the invoices on the statement (what the commission is worked out on)."""
    return sum((line["net"] for line in statement.lines), Decimal("0.00"))


def statement_csv(partner: dict, statement: Statement) -> str:
    """The statement as a CSV file for the partner: one line per paid invoice, then the total."""
    name, month = partner["name"], statement.month
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Partner", "Month", "Order", "Invoice", "Paid on", "Net", "Rate", "Commission"])
    for line in statement.lines:
        writer.writerow([name, month, line["order_id"], line["invoice_no"], line["paid_date"],
                         f"{line['net']:.2f}", rate_text(line["rate"]), f"{line['commission']:.2f}"])
    writer.writerow([name, month, "Total", "", "", f"{net_paid(statement):.2f}", "", f"{statement.total:.2f}"])
    return out.getvalue()


# --- Deliveries -------------------------------------------------------------------------------

def upcoming_weeks(now: date, count: int = WEEKS_AHEAD) -> list[str]:
    """This ISO week and the ones after it, e.g. ["2026-W51", "2026-W52", ...]."""
    weeks = []
    for ahead in range(count):
        year, week, _weekday = (now + timedelta(weeks=ahead)).isocalendar()
        weeks.append(f"{year}-W{week:02d}")
    return weeks


def day_date(week: str, day: str) -> date:
    """The calendar date of a plan day: ("2027-W01", "Mon") -> 4 January 2027."""
    year, week_number = int(week[:4]), int(week[6:])
    return date.fromisocalendar(year, week_number, DAYS.index(day) + 1)


def load_percent(used: float, capacity: float) -> int:
    """How full a van is, as a whole percentage. Over 100 means overloaded."""
    if capacity <= 0:
        return 100 if used > 0 else 0  # no capacity typed in for the van: anything at all fills it
    return round(used / capacity * 100)
