"""Today: the first screen of the morning. What needs a person, at a glance.

Run the app with:  streamlit run app/Today.py
"""

from datetime import date, datetime

import streamlit as st

from common import greeting, money, order_link, page_setup, store
from orderdesk.config import today
from orderdesk.pipeline import SPEC_STATUSES
from orderdesk.rules.spec import missing_fields

INBOX_PAGE = "pages/1_Inbox.py"
URGENT_PREFIX = "URGENT: "  # how the inbox pipeline marks an urgent message's note
LIST_LENGTH = 5  # the lists are a glance, not a report


# --- The numbers (plain functions of the Sheet's rows) --------------------------------------

def urgent_messages(inbox: list[dict], suggestions: list[dict]) -> list[dict]:
    """Urgent messages not yet dealt with (their suggestions still wait), newest first."""
    waiting = {row["message_id"] for row in suggestions if row["state"] == "pending"}
    urgent = [row for row in inbox if row["note"].startswith(URGENT_PREFIX) and row["message_id"] in waiting]
    return sorted(urgent, key=lambda row: row["received_at"], reverse=True)


def parse_date(text) -> date | None:
    """The date at the start of a Sheet cell ("2026-12-10" or "2026-12-10 09:00"), or None."""
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None  # blank or hand-typed: treated as unknown


def days_waiting(order: dict, inbox: list[dict], now: date) -> int:
    """Days since we last heard from the customer about this order (or since it was created)."""
    heard = [parse_date(row["received_at"]) for row in inbox if row["matched_order_id"] == order["order_id"]]
    known = [day for day in heard if day is not None]
    last = max(known) if known else parse_date(order["created"])
    return (now - last).days if last else 0


def waiting_on_customers(orders: list[dict], inbox: list[dict], now: date) -> list[tuple[dict, int]]:
    """(order, days waiting) for every order awaiting the customer, longest wait first."""
    waiting = [(order, days_waiting(order, inbox, now)) for order in orders if order["status"] == "Awaiting customer"]
    return sorted(waiting, key=lambda pair: pair[1], reverse=True)


def ready_to_quote(orders: list[dict], items: list[dict]) -> list[dict]:
    """Orders the rules can price now: every item complete, still at the spec stage, no quote yet."""
    ready = []
    for order in orders:
        its_items = [item for item in items if item["order_id"] == order["order_id"]]
        complete = bool(its_items) and all(missing_fields(item) == [] for item in its_items)
        no_quote = order["quote_total_inc_vat"] in (None, "")
        if complete and no_quote and order["status"] in SPEC_STATUSES:
            ready.append(order)
    return ready


def week_label(day: date) -> str:
    """The ISO week the delivery plans use, e.g. 2026-W51."""
    year, week, _weekday = day.isocalendar()
    return f"{year}-W{week:02d}"


def deliveries_in_week(deliveries: list[dict], week: str) -> int:
    """How many orders are booked to go out this week."""
    return len({row["order_id"] for row in deliveries if row["plan_week"] == week})


def unpaid_invoices(invoices: list[dict]) -> tuple[float, int]:
    """(total still owed, number of invoices) for invoices not marked paid."""
    unpaid = [row for row in invoices if row["paid"] != "yes"]
    total = 0.0
    for row in unpaid:
        try:
            total += float(row["balance_due"] or 0)
        except ValueError:
            pass  # hand-typed text in the cell: it can't be added up, and shows on the Paperwork page
    return total, len(unpaid)


# --- The page ---------------------------------------------------------------------------------

def show_urgent(messages: list[dict]) -> None:
    st.subheader("Needs attention today")
    if not messages:
        st.caption("Nothing urgent right now.")
    for row in messages[:LIST_LENGTH]:
        st.markdown(f"**{row['sender_name'] or row['sender']}** · {row['received_at']}")
        st.caption(row["note"].removeprefix(URGENT_PREFIX))
        st.page_link(INBOX_PAGE, label="Open in the inbox", icon=":material/inbox:")


def show_waiting(waiting: list[tuple[dict, int]], names: dict[str, str]) -> None:
    st.subheader("Waiting on customers")
    if not waiting:
        st.caption("No orders are waiting on customers.")
    for order, days in waiting[:LIST_LENGTH]:
        order_link(order["order_id"])
        st.caption(f"{names.get(order['customer_id'], 'Unknown customer')} · waiting {days} days")


def show_ready(ready: list[dict], names: dict[str, str]) -> None:
    st.subheader("Ready to quote")
    if not ready:
        st.caption("No orders are ready to quote.")
    for order in ready[:LIST_LENGTH]:
        order_link(order["order_id"])
        st.caption(f"{names.get(order['customer_id'], 'Unknown customer')} · {order['project_name'] or 'No project name'}")


name = page_setup("Today")
now = today()
st.title(greeting(name, datetime.now().hour))
st.caption(f"{now:%A} {now.day} {now:%B %Y}")

sheet = store()
orders, items, inbox = sheet.read("Orders"), sheet.read("OrderItems"), sheet.read("Inbox")
suggestions, invoices, deliveries = sheet.read("Suggestions"), sheet.read("Invoices"), sheet.read("Deliveries")
names = {row["customer_id"]: row["name"] for row in sheet.read("Customers")}

waiting = waiting_on_customers(orders, inbox, now)
ready = ready_to_quote(orders, items)
this_week = week_label(now)
owed, unpaid_count = unpaid_invoices(invoices)

columns = st.columns(5)
columns[0].metric("Suggestions awaiting approval", sum(1 for row in suggestions if row["state"] == "pending"))
with columns[0]:
    st.page_link(INBOX_PAGE, label="Review them", icon=":material/inbox:")
columns[1].metric("Waiting on customers", len(waiting))
if waiting:
    columns[1].caption(f"Oldest: {waiting[0][1]} days")
columns[2].metric("Ready to quote", len(ready))
columns[3].metric("Deliveries this week", deliveries_in_week(deliveries, this_week))
columns[3].caption(f"Week {this_week}")
columns[4].metric("Unpaid invoices", money(owed))
columns[4].caption(f"{unpaid_count} invoices")

st.divider()
left, middle, right = st.columns(3)
with left:
    show_urgent(urgent_messages(inbox, suggestions))
with middle:
    show_waiting(waiting, names)
with right:
    show_ready(ready, names)
