"""Paperwork: the job card for the workshop, the invoice for the customer, and which invoices are paid.

The trust rule on screen: every figure on an invoice comes from the pricing
rules. If the total typed in the Sheet disagrees with them, the invoice is
refused with both figures shown, and a person decides how to fix it.
Nothing is written to the Sheet until a button is clicked.
"""

from decimal import InvalidOperation

import streamlit as st

from back_office import can_invoice, explain, paid_key, recent_invoices
from common import flash, money, order_link, page_header, page_setup, plain, show_flash, status_badge, store
from orderdesk.config import today
from orderdesk.paperwork.invoice import InvoiceChanged, create_invoice
from orderdesk.paperwork.job_card import job_card_pdf
from orderdesk.rules.pricing import IncompleteSpec, NeedsBespokePrice, QuoteMismatch
from orderdesk.schema import item_sort_key
from orderdesk.store.base import RowNotFound, StaleWrite

# Everything create_invoice can refuse with. Each gets a plain sentence from explain().
INVOICE_PROBLEMS = (QuoteMismatch, IncompleteSpec, NeedsBespokePrice, InvoiceChanged, RowNotFound, StaleWrite,
                    InvalidOperation, ValueError)
TABLE_COLUMNS = [3, 2, 2, 2, 2, 2, 1]  # relative widths of the invoice table's columns (invoice numbers are long)


# --- Job card and invoice for one order --------------------------------------------------------

def pick_order(orders: list[dict], names: dict[str, str]) -> str | None:
    """A searchable list of orders. Nothing is chosen at first, so no PDF is drawn until asked."""
    labels = {row["order_id"]: f"{row['order_id']} · {names.get(row['customer_id']) or 'Unknown customer'} · "
                               f"{row['status'] or 'No status'}" for row in orders}
    # Option labels are shown as plain text (no Markdown), so customer names are safe here.
    return st.selectbox("Order", sorted(labels), format_func=labels.get, index=None,
                        placeholder="Choose an order", key="paperwork_order")


def make_invoice(order_id: str, existed: bool) -> None:
    """Create the invoice (or draw an existing one again). The only place this page writes an invoice.

    create_invoice checks the Sheet's quote total against the rules before writing
    anything, so a refusal leaves the Sheet exactly as it was.
    """
    st.session_state.pop("paperwork_invoice", None)  # never offer an older PDF after a refusal
    try:
        result = create_invoice(store(), order_id)
    except INVOICE_PROBLEMS as error:
        st.error(explain(error, order_id))
        return
    st.session_state["paperwork_invoice"] = {"order_id": order_id, "invoice_no": result.invoice_no, "pdf": result.pdf}
    if existed:
        st.info(f"{result.invoice_no} was already issued for {order_id}; here it is again, unchanged.")
    else:
        st.success(f"Invoice {result.invoice_no} saved to the Invoices tab and {order_id} marked Invoiced. "
                   f"Total {money(result.quote.total)}, balance due {money(result.balance_due)}.")


def show_paperwork(order: dict, customer: dict, items: list[dict], invoiced_orders: set[str]) -> None:
    order_id = order["order_id"]
    quoted = order["quote_total_inc_vat"]
    st.markdown(f"{status_badge(order['status'])} · Quote total in the Sheet: "
                f"{plain(money(quoted)) if quoted not in (None, '') else 'not set yet'}")

    job_card, invoice = st.columns(2)
    # Drawing a job card writes nothing, so it is ready to download straight away.
    job_card.download_button("Job card (PDF)", data=job_card_pdf(order, customer, items),
                             file_name=f"job-card-{order_id}.pdf", mime="application/pdf", on_click="ignore",
                             icon=":material/construction:")
    allowed = can_invoice(order, invoiced_orders)
    clicked = invoice.button("Invoice (PDF)", key="make_invoice", type="primary", icon=":material/receipt_long:",
                             disabled=not allowed,
                             help="The first time, this saves the invoice to the Sheet. After that it draws it again.")
    if not allowed:
        invoice.caption("Invoices are made once the order is delivered.")
    elif clicked:  # the rule is checked here as well as by greying the button out
        make_invoice(order_id, existed=order_id in invoiced_orders)

    ready = st.session_state.get("paperwork_invoice")
    if ready and ready["order_id"] == order_id:
        st.download_button(f"Download {ready['invoice_no']} (PDF)", data=ready["pdf"], icon=":material/download:",
                           file_name=f"{ready['invoice_no']}.pdf", mime="application/pdf", on_click="ignore")


# --- Which invoices are paid ---------------------------------------------------------------------

def invoice_table(shown: list[dict]) -> None:
    """One row per invoice, with a paid tick. Ticking changes nothing until "Save paid changes"."""
    header = st.columns(TABLE_COLUMNS)
    for column, title in zip(header, ["Invoice", "Order", "Issued", "Total", "Balance due", "Paid on", "Paid"]):
        column.markdown(f"**{title}**")
    for row in shown:
        cells = st.columns(TABLE_COLUMNS, vertical_alignment="center")
        cells[0].text(row["invoice_no"])
        with cells[1]:
            order_link(row["order_id"])
        cells[2].text(row["issued"])
        cells[3].text(money(row["total"]))
        cells[4].text(money(row["balance_due"]))
        cells[5].text(row["paid_date"] or "-")
        cells[6].toggle("Paid", value=row["paid"] == "yes", key=paid_key(row), label_visibility="collapsed")


def move_order_with_payment(order_id: str, paid: bool) -> None:
    """Keep the order's status in step with its invoice: Invoiced -> Paid, or back again if un-ticked.

    `expect` means only an order still at the matching status moves. One someone
    set by hand to anything else is left alone: their choice wins, so StaleWrite
    (and an order deleted from the Sheet) are ignored here.
    """
    before, after = ("Invoiced", "Paid") if paid else ("Paid", "Invoiced")
    try:
        store().update("Orders", {"order_id": order_id}, {"status": after}, expect={"status": before})
    except (StaleWrite, RowNotFound):
        pass


def save_paid_changes(shown: list[dict]) -> None:
    """Write the ticks that differ from the Sheet: paid "yes" with today's date, or "no" with no date.

    `expect` is the value the person saw, so an edit made in the Sheet meanwhile is never overwritten.
    """
    saved, problems = [], []
    for row in shown:
        ticked = st.session_state[paid_key(row)]
        if ticked == (row["paid"] == "yes"):
            continue
        changes = {"paid": "yes", "paid_date": today().isoformat()} if ticked else {"paid": "no", "paid_date": ""}
        try:
            store().update("Invoices", {"invoice_no": row["invoice_no"]}, changes, expect={"paid": row["paid"]})
        except (StaleWrite, RowNotFound) as error:
            problems.append(explain(error, row["invoice_no"]))
            continue
        move_order_with_payment(row["order_id"], paid=ticked)
        saved.append(f"{row['invoice_no']} ({row['order_id']})")

    if not saved and not problems:
        st.info("No paid ticks were changed, so there was nothing to save.")
    elif problems:
        for problem in problems:
            st.warning(problem)
        if saved:
            st.success(f"Saved: {', '.join(saved)}.")
    else:
        flash("success", f"Saved: {', '.join(saved)}.")
        st.rerun()  # redraw the table, so "Paid on" shows the new dates


# --- The page ------------------------------------------------------------------------------------

page_setup("Paperwork", ":material/description:")
show_flash()
page_header("Paperwork", "Job cards for the workshop and invoices for customers. "
                         "Every figure comes from the pricing rules.")

sheet = store()
orders = sheet.read("Orders")
customers = {row["customer_id"]: row for row in sheet.read("Customers")}

st.subheader("Job card and invoice")
with st.container(border=True):
    if not orders:
        st.info("No orders in the Sheet yet.")
    else:
        chosen = pick_order(orders, {cid: row["name"] for cid, row in customers.items()})
        if chosen is None:
            st.caption("Choose an order to make its job card or invoice.")
        else:
            order = next(row for row in orders if row["order_id"] == chosen)
            items = sorted((row for row in sheet.read("OrderItems") if row["order_id"] == chosen), key=item_sort_key)
            invoiced_orders = {row["order_id"] for row in sheet.read("Invoices")}
            show_paperwork(order, customers.get(order["customer_id"], {}), items, invoiced_orders)

st.subheader("Recent invoices")
shown = recent_invoices(sheet.read("Invoices"))  # read after any new invoice, so it shows straight away
if not shown:
    st.caption("No invoices yet.")
else:
    st.caption("Tick the invoices that are paid, then save. The date paid is today's date.")
    with st.container(border=True):
        invoice_table(shown)
    if st.button("Save paid changes", key="save_paid", icon=":material/save:"):
        save_paid_changes(shown)
