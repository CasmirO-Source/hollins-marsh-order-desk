"""Today: the first screen of the morning. What needs a person, at a glance.

Run the app with:  streamlit run app/Today.py
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import streamlit as st

from common import (greeting, money, order_link, page_header, page_setup, parse_date, plain, recent_urgent,
                    status_badge, store, urgent_reason)
from orderdesk.config import today
from orderdesk.pipeline import SPEC_STATUSES
from orderdesk.rules.spec import missing_fields

INBOX_PAGE = "pages/1_Inbox.py"
LIST_LENGTH = 5  # the lists are a glance, not a report
KPI_MIN_WIDTH = 250  # pixels: the narrowest a card gets before the grid drops a column


# --- The numbers (plain functions of the Sheet's rows) --------------------------------------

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


def unpaid_invoices(invoices: list[dict]) -> tuple[Decimal, int]:
    """(total still owed, number of invoices) for invoices not marked paid. Decimal, so pennies add up exactly."""
    unpaid = [row for row in invoices if row["paid"] != "yes"]
    total = Decimal("0")
    for row in unpaid:
        try:
            total += Decimal(str(row["balance_due"] or 0))
        except InvalidOperation:
            pass  # hand-typed text in the cell: it can't be added up, and shows on the Paperwork page
    return total, len(unpaid)


# --- The page ---------------------------------------------------------------------------------

def order_card(order: dict, names: dict[str, str], detail: str, pill: str = "") -> None:
    """One order as a small card: its link and status pill on top, the customer's name, then one line of detail.

    The pill shows the order's status from the Sheet, unless the list gives its own (e.g. "Ready to quote")."""
    with st.container(border=True, gap="xsmall"):
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            order_link(order["order_id"])
            pill_text = f":blue-badge[{pill}]" if pill else status_badge(order["status"])
            st.markdown(pill_text, width="content")
        # The name is Sheet text, so plain() stops Markdown acting on it. Bold and dark, so it's easy to read.
        st.markdown(f"**{plain(names.get(order['customer_id'], 'Unknown customer'))}**")
        st.caption(detail)


def show_urgent(messages: list[dict]) -> None:
    st.subheader("Needs attention today")
    if not messages:
        st.caption("Nothing urgent right now.")
    for row in messages[:LIST_LENGTH]:
        with st.container(border=True, gap="xsmall"):
            st.markdown(f"**{plain(row['sender_name'] or row['sender'])}** · {row['received_at']}")
            st.markdown(plain(urgent_reason(row["note"])))
            with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
                st.badge("Urgent", icon=":material/priority_high:", color="red")
                st.page_link(INBOX_PAGE, label="Open in the inbox", icon=":material/inbox:")


def note_if_cut(total: int, where: str) -> None:
    """Say so when a list shows only the first few, so the count above it adds up."""
    if total > LIST_LENGTH:
        st.caption(f"Showing the {LIST_LENGTH} longest of {total}. See {where} for the rest.")


def show_waiting(waiting: list[tuple[dict, int]], names: dict[str, str]) -> None:
    st.subheader("Waiting on customers")
    if not waiting:
        st.caption("No orders are waiting on customers.")
    for order, days in waiting[:LIST_LENGTH]:
        order_card(order, names, f":material/schedule: Waiting {days} days")
    note_if_cut(len(waiting), "Orders")


def show_ready(ready: list[dict], names: dict[str, str]) -> None:
    st.subheader("Ready to quote")
    if not ready:
        st.caption("No orders are ready to quote.")
    for order in ready[:LIST_LENGTH]:
        order_card(order, names, plain(order["project_name"] or "No project name"), pill="Ready to quote")
    note_if_cut(len(ready), "Orders")


name = page_setup("Today", ":material/today:")
now = today()
page_header(greeting(name, datetime.now().hour), f"{now:%A} {now.day} {now:%B %Y}")

sheet = store()
orders, items, inbox = sheet.read("Orders"), sheet.read("OrderItems"), sheet.read("Inbox")
suggestions, invoices, deliveries = sheet.read("Suggestions"), sheet.read("Invoices"), sheet.read("Deliveries")
names = {row["customer_id"]: row["name"] for row in sheet.read("Customers")}

waiting = waiting_on_customers(orders, inbox, now)
ready = ready_to_quote(orders, items)
# An order whose customer has sent every detail isn't waiting on them any more, even though its
# status only moves on once it's priced. So it shows under "Ready to quote" only, never in both lists.
ready_ids = {order["order_id"] for order in ready}
waiting = [(order, days) for order, days in waiting if order["order_id"] not in ready_ids]
this_week = week_label(now)
owed, unpaid_count = unpaid_invoices(invoices)

# The five numbers as cards in a grid. Three columns on a laptop; on a narrower screen (or zoomed in)
# the grid drops to two, then one, so the full labels and the pound amounts always fit.
# The first card is the one that needs a person, so it is two rows tall.
cards = st.grid(3, min_column_width=KPI_MIN_WIDTH, border=True)
with cards.cell(row_span=2):
    st.metric("Suggestions awaiting approval", sum(1 for row in suggestions if row["state"] == "pending"))
    st.caption("Changes Claude found in customers' messages. None reaches an order until a person approves it.")
    st.page_link(INBOX_PAGE, label="Review them", icon=":material/arrow_forward:")
with cards.cell():
    st.metric("Waiting on customers", len(waiting), help="Days count from the customer's last message.")
    st.caption(f"Oldest: {waiting[0][1]} days" if waiting else "Nobody to chase")
with cards.cell():
    st.metric("Deliveries this week", deliveries_in_week(deliveries, this_week))
    st.caption(f"Week {this_week}")
with cards.cell():
    st.metric("Ready to quote", len(ready), help="Every item has all its details, and there's no quote yet.")
    st.caption("Every detail in, no quote yet")
with cards.cell():
    st.metric("Unpaid invoices", money(owed), help="The balance still due on every invoice not ticked as paid.")
    st.caption(f"{unpaid_count} invoices")

# The three lists side by side, reflowing the same way as the cards above.
st.space("small")
lists = st.grid(3, min_column_width=KPI_MIN_WIDTH, gap="medium")
with lists.cell():
    show_urgent(recent_urgent(inbox, now))
with lists.cell():
    show_waiting(waiting, names)
with lists.cell():
    show_ready(ready, names)
