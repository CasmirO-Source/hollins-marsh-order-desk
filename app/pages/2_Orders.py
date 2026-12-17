"""Orders: one order at a time. Its spec, what's still missing, the quote, the chase message and its history.

Open an order from the search, or with a link such as ?order=HM-1042.

Three rules hold on this page:
- Nothing is written when the page loads. Only a button click writes to the Sheet.
- Buttons that write use on_click callbacks. Streamlit fixes a callback's arguments
  when it draws the button, so they hold what the person was looking at, and
  `expect=` makes the Sheet refuse the write if someone changed it in the meantime.
  The two buttons that wait for Claude (Draft a new chase, Ask) run inline instead,
  so their spinner shows next to them.
- Customer text (names, messages, quotes, Claude's drafts and answers) is shown with
  st.text, st.code or a text box, which never apply Markdown or HTML to it.
"""

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

import streamlit as st

from common import (CHANGED_IN_SHEET, catalogue, channel_name, chase_channel, find_orders, flash, item_lines,
                    latest_draft, missing_words, money, page_header, page_setup, plain, problem, show_flash,
                    show_problem, still_needed, status_badge, store, timeline, why_not_priceable, words_for)
from orderdesk.ai.ask import ask_order
from orderdesk.ai.client import AIError
from orderdesk.ai.draft import draft_chase
from orderdesk.paperwork.invoice import calculate_and_save_quote
from orderdesk.pipeline import suggest_next_status
from orderdesk.rules.pricing import IncompleteSpec, NeedsBespokePrice, build_quote
from orderdesk.schema import STATUSES
from orderdesk.store.base import RowNotFound, StaleWrite

ALL_STATUSES = "All statuses"
RESULTS_SHOWN = 25  # a list to pick from, not a report: search to narrow it down
RECENT_MESSAGES = 5  # how many of the order's latest messages Claude sees when drafting
TIMELINE_HEIGHT = 480  # pixels; a long history scrolls inside its card instead of stretching the page
# Up to and including "Quoted" the price isn't agreed yet, so recalculating it needs no extra tick.
NOT_YET_AGREED = STATUSES[:STATUSES.index("Quoted") + 1]
GONE = "This order is no longer in the Sheet. Reload and search for it again."


# --- Finding an order --------------------------------------------------------------------------

def open_order(order_id: str) -> None:
    """Callback for a search result: show this order.

    It goes in the address (?order=HM-1042), so it stays open while the person
    works and a reload keeps it. (A page link to this same page would show the
    order once but leave the address unchanged, so the next click lost it.)
    """
    st.query_params["order"] = order_id


def show_finder(orders: list[dict], customers: dict[str, dict], expanded: bool) -> None:
    """Search box and status filter, then the matching orders, each with a button that opens it."""
    with st.expander("Find an order", expanded=expanded, icon=":material/search:"):
        search_col, status_col = st.columns([3, 1])
        search = search_col.text_input("Search", key="search",
                                       placeholder="Order number, name, postcode, phone, email or Instagram")
        status = status_col.selectbox("Status", [ALL_STATUSES, *STATUSES], key="status_filter")
        found = find_orders(orders, customers, search, None if status == ALL_STATUSES else status)
        if not orders:
            st.caption("No orders in the Sheet yet.")
        elif not found:
            st.caption("No orders match.")
        elif len(found) > RESULTS_SHOWN:
            st.caption(f"Showing the newest {RESULTS_SHOWN} of {len(found)} orders. Search to narrow it down.")
        for order in found[:RESULTS_SHOWN]:
            link_col, who_col, status_col = st.columns([1, 4, 2], vertical_alignment="center")
            link_col.button(order["order_id"], key=f"open_{order['order_id']}", type="tertiary",
                            on_click=open_order, args=(order["order_id"],))
            customer = customers.get(order["customer_id"], {})
            who_col.text(f"{customer.get('name') or 'Unknown customer'} · {order['project_name']} · "
                         f"{order['delivery_postcode']}")
            status_col.markdown(status_badge(order["status"]))


# --- Header and status ------------------------------------------------------------------------

def save_status(order_id: str, shown_status: str, box_key: str) -> None:
    """Callback for Save status. Writes the chosen status unless the Sheet changed since the page showed it.

    The selectbox only offers the statuses on the list, so no other check is needed.
    """
    chosen = st.session_state[box_key]
    if chosen is None:  # the Sheet holds a status that isn't on the list, and none was picked
        problem("status", "Choose a status first.")
        return
    try:
        store().update("Orders", {"order_id": order_id}, {"status": chosen}, expect={"status": shown_status})
    except StaleWrite:
        problem("status", CHANGED_IN_SHEET)
    except RowNotFound:
        problem("status", GONE)
    else:
        flash("success", f"Status saved: {chosen}.")


def show_header(order: dict, customer: dict, partner: str, items: list[dict]) -> None:
    """The order's card: number, status pill, customer and project on the left; changing the status on the right."""
    about_col, status_col = st.container(border=True).columns([3, 2], gap="large")
    with about_col:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.header(order["order_id"], width="content")
            st.markdown(status_badge(order["status"]), width="content")
        st.text(f"{customer.get('name') or 'Unknown customer'} · {order['project_name'] or 'No project name'}")
        st.text(f"Partner: {partner or 'none'} · Delivery week: {order['target_delivery_week'] or 'not set'}")

    with status_col:
        # The key includes the status in the Sheet, so if the Sheet changes the box
        # starts again from the new status instead of keeping an old choice.
        box_key = f"status_{order['order_id']}_{order['status']}"
        shown = STATUSES.index(order["status"]) if order["status"] in STATUSES else None
        with st.container(horizontal=True, vertical_alignment="bottom"):
            st.selectbox("Change status", STATUSES, index=shown, key=box_key, placeholder="Choose a status")
            st.button("Save status", key="save_status", on_click=save_status,
                      args=(order["order_id"], order["status"], box_key))
        suggested = suggest_next_status(order, items)
        if suggested and suggested != order["status"]:
            st.caption(f"Suggested next: {suggested}")
        show_problem("status")


# --- Items and what's missing ------------------------------------------------------------------

def show_items(items: list[dict], pending: list[dict]) -> None:
    st.subheader("Items")
    if not items:
        st.info("No items on this order yet. They appear once a message describing them is approved in the Inbox.")
    for item in items:
        with st.container(border=True):
            st.markdown(f"**Item {item['item_no']}**")
            st.text("\n".join(item_lines(item, pending)))
            if item["notes"]:
                st.text(f"Notes: {item['notes']}")
    waiting = sum(1 for row in pending if row["type"] == "new_item")
    if waiting:
        st.caption(f"Plus {waiting} new item(s) waiting for approval in the Inbox.")


def show_still_needed(needed: dict, items: list[dict]) -> None:
    st.subheader("Still needed from the customer")
    with st.container(border=True):
        if not items:
            st.caption("Everything: we don't know what they'd like yet.")
        elif not needed:
            st.caption("Nothing: every detail the factory needs is in the Sheet or waiting for approval.")
        products = {item["item_no"]: item["product"] or "product not chosen" for item in items}
        for item_no, fields in needed.items():
            st.text(f"Item {item_no} ({products[item_no]}): {words_for(fields)}")


# --- Quote and adjustments --------------------------------------------------------------------

def calculate_quote(order_id: str, shown_total: float | None) -> None:
    """Callback for Calculate quote: the fixed rules price the order and the total is saved on it.

    `shown_total` is the total the page showed, so a total typed into the Sheet
    since then is never overwritten (the Sheet refuses with StaleWrite).
    """
    try:
        quote = calculate_and_save_quote(store(), order_id, shown_total)
    except IncompleteSpec as error:
        problem("quote", f"Can't price yet: {missing_words(error.missing)}.")
    except NeedsBespokePrice as error:
        problem("quote", f"Item {error.item_no} is wider than our widest standard size, so a person must price it.")
    except ValueError as error:  # e.g. a misspelt product typed into the Sheet
        problem("quote", f"Can't price this order: {plain(error)}. Correct it in the Sheet, then try again.")
    except InvalidOperation:  # e.g. "forty pounds" typed in an adjustment's amount
        problem("quote", "Can't price this order: one of its money cells in the Sheet (an adjustment's amount "
                         "or the quote total) isn't a plain number. Correct it in the Sheet, then try again.")
    except StaleWrite:
        problem("quote", CHANGED_IN_SHEET)
    except RowNotFound:
        problem("quote", GONE)
    else:
        if shown_total is not None and money(shown_total) != money(quote.total):
            flash("success", f"Quote saved: the total changed from {plain(money(shown_total))} "
                             f"to {money(quote.total)}.")
        else:
            flash("success", f"Quote saved: {money(quote.total)} including VAT.")


def price_now(order: dict, items: list[dict], adjustments: list[dict]):
    """What the rules give for the order right now, or None if they can't price it yet. Reading only."""
    try:
        return build_quote(order, items, adjustments, catalogue())
    except (IncompleteSpec, NeedsBespokePrice, ValueError, InvalidOperation):
        return None


def show_quote(order: dict, items: list[dict], adjustments: list[dict]) -> None:
    st.subheader("Quote")
    with st.container(border=True):
        quote_panel(order, items, adjustments)


def quote_panel(order: dict, items: list[dict], adjustments: list[dict]) -> None:
    """The Calculate quote button, then the saved total and the lines behind it."""
    saved = order["quote_total_inc_vat"]
    reason = why_not_priceable(items)
    quote = None if reason else price_now(order, items, adjustments)
    total_differs = saved is not None and quote is not None and money(saved) != money(quote.total)
    # The saved total is the Sheet's cell, maybe hand-typed text, so it goes through plain()
    # before any Markdown. The rules' total is always a number, so it needs nothing.
    saved_text = plain(money(saved))

    # Past "Quoted", the saved total is the price agreed with the customer, so
    # changing it must be a deliberate tick, not one click. The key holds both
    # figures, so if either changes the tick is cleared and must be given again.
    confirmed = True
    if total_differs and order["status"] not in NOT_YET_AGREED:
        confirmed = st.checkbox(f"Change the agreed total from {saved_text} to {money(quote.total)}",
                                key=f"confirm_quote_{order['order_id']}_{saved}_{quote.total}")
    st.button("Calculate quote", key="calculate_quote", type="primary", disabled=bool(reason) or not confirmed,
              icon=":material/calculate:",
              help=reason or "Price the order with the fixed rules and save the total on the order",
              on_click=calculate_quote, args=(order["order_id"], saved))
    if reason:
        st.caption(reason)
    show_problem("quote")

    if saved is None:
        st.caption("No quote saved on this order yet.")
        return
    if quote is None:
        st.markdown(f"Saved quote total: **{saved_text}**. The lines can't be shown until the order can be priced.")
        return
    st.dataframe([{"Item": line.item_no or "", "Description": line.description,
                   "Amount before VAT": money(line.amount_ex_vat)} for line in quote.lines], hide_index=True,
                 alt="The quote line by line, before VAT")  # alt: the table's name for screen readers
    st.markdown(f"Net {money(quote.net)} · VAT {money(quote.vat)} · **Total {money(quote.total)}**")
    if total_differs:
        st.warning(f"The total saved on the order ({saved_text}) differs from what the rules give now "
                   f"({money(quote.total)}). If {saved_text} is the price agreed with the customer, add an "
                   "adjustment below to make up the difference; if the rules are right, press Calculate quote.")


def add_adjustment(order_id: str, reviewer: str) -> None:
    """Callback for Add adjustment: an extra line on the quote, such as a cut-out or a discount."""
    keys = {name: f"adj_{name}_{order_id}" for name in ("description", "amount", "reason")}
    description = st.session_state[keys["description"]].strip()
    reason = st.session_state[keys["reason"]].strip()
    amount = Decimal(str(st.session_state[keys["amount"]])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if not description or not reason or amount == 0:
        problem("adjustment", "Give the adjustment a description, an amount and a reason.")
        return
    sheet = store()
    sheet.append("OrderAdjustments", [{
        "adjustment_id": sheet.next_id("OrderAdjustments", "adjustment_id", "A-", 4), "order_id": order_id,
        "description": description, "amount_ex_vat": float(amount), "reason": reason,
        "added_by": reviewer, "added_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }])
    for key in keys.values():  # empty the form, ready for the next one
        st.session_state[key] = 0.0 if key == keys["amount"] else ""
    flash("success", "Adjustment added. Press Calculate quote to include it in the saved total.")


def show_adjustments(order_id: str, adjustments: list[dict], reviewer: str) -> None:
    st.markdown("**Adjustments**")
    if adjustments:
        st.dataframe([{"Description": row["description"], "Amount before VAT": money(row["amount_ex_vat"]),
                       "Reason": row["reason"], "Added by": row["added_by"], "When": row["added_at"]}
                      for row in adjustments], hide_index=True, alt="Adjustments to this order's quote")
    with st.form(f"adjustment_{order_id}"):
        st.text_input("Description", key=f"adj_description_{order_id}", placeholder="e.g. Cut-out for pipework")
        st.number_input("Amount before VAT (£), negative for a discount", key=f"adj_amount_{order_id}",
                        step=5.0, format="%.2f")
        st.text_input("Reason", key=f"adj_reason_{order_id}")
        st.form_submit_button("Add adjustment", key="add_adjustment", on_click=add_adjustment,
                              args=(order_id, reviewer))
    show_problem("adjustment")


# --- Chase message -------------------------------------------------------------------------------

def mark_draft(draft_id: str, state: str, text_key: str) -> None:
    """Callback for Mark as sent / Discard. Refused if someone already dealt with the draft."""
    changes = {"state": state, "body": st.session_state[text_key]} if state == "sent" else {"state": state}
    try:
        store().update("Drafts", {"draft_id": draft_id}, changes, expect={"state": "draft"})
    except StaleWrite:
        problem("chase", CHANGED_IN_SHEET)
    except RowNotFound:
        problem("chase", "This draft is no longer in the Sheet. Reload and try again.")
    else:
        flash("success", "Marked as sent." if state == "sent" else "Draft discarded.")


def show_draft(draft: dict | None) -> None:
    """The latest chase for the order: editable while it's a draft, a one-line note once dealt with."""
    if draft is None:
        st.caption("No chase drafted yet.")
        return
    if draft["state"] != "draft":
        st.caption(f"Last chase marked as {plain(draft['state'])} (drafted {plain(draft['created_at'])}).")
        return
    text_key = f"draft_text_{draft['draft_id']}"
    st.caption(f"Drafted {draft['created_at']} · send by {channel_name(draft['channel'])}")
    text = st.text_area("Chase message (edit before sending)", value=draft["body"], key=text_key, height=160)
    buttons = st.container(horizontal=True)
    copy = buttons.button("Copy", key="copy_draft", icon=":material/content_copy:")
    buttons.button("Mark as sent", key="mark_sent", on_click=mark_draft, args=(draft["draft_id"], "sent", text_key))
    buttons.button("Discard", key="discard_draft", on_click=mark_draft, args=(draft["draft_id"], "discarded", text_key))
    if copy:
        st.code(text, language=None, wrap_lines=True)  # has a copy button in its corner
        st.caption("Use the copy button in the box's corner, send it, then press Mark as sent.")


def show_chase(order: dict, customer: dict, items: list[dict], needed: dict, messages: list[dict],
               drafts: list[dict]) -> None:
    st.subheader("Chase message")
    with st.container(border=True):
        chase_panel(order, customer, items, needed, messages, drafts)


def chase_panel(order: dict, customer: dict, items: list[dict], needed: dict, messages: list[dict],
                drafts: list[dict]) -> None:
    """The latest draft, and the button that asks Claude for a new one."""
    show_draft(latest_draft(drafts))
    show_problem("chase")
    if needed:
        reason = None
    elif items:
        reason = "Nothing is missing, so there is nothing to chase."
    else:
        reason = "No items yet, so there are no details to chase."  # new enquiries are answered from the Inbox
    if st.button("Draft a new chase", key="draft_chase", disabled=bool(reason), help=reason,
                 icon=":material/edit_note:"):
        newest = messages[-1] if messages else {}
        try:
            with st.spinner("Claude is drafting…"):
                body = draft_chase(order, customer, items, needed, [], chase_channel(messages),
                                   messages[-RECENT_MESSAGES:], catalogue())
        except AIError as error:
            st.error(f"Claude couldn't write the draft: {error}")
            return
        sheet = store()
        sheet.append("Drafts", [{
            "draft_id": sheet.next_id("Drafts", "draft_id", "D-", 5), "order_id": order["order_id"],
            "message_id": newest.get("message_id", ""), "channel": chase_channel(messages), "body": body,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "state": "draft",
        }])
        flash("success", "New chase drafted. Read it, then copy and send it.")
        st.rerun()


# --- Timeline and Ask ---------------------------------------------------------------------------

def show_timeline(messages: list[dict], changes: list[dict]) -> None:
    st.subheader("Timeline")
    entries = timeline(messages, changes)
    if not entries:
        st.caption("No messages or approved changes yet.")
        return
    with st.container(border=True, height=TIMELINE_HEIGHT if len(entries) > 4 else "content"):
        for heading, text in entries:
            st.caption(heading)
            st.text(text)


def show_ask(order: dict, items: list[dict], messages: list[dict], changes: list[dict]) -> None:
    """A question about the order, answered by Claude from its messages, with the messages it used."""
    st.subheader("Ask about this order")
    with st.container(border=True):
        ask_panel(order, items, messages, changes)


def ask_panel(order: dict, items: list[dict], messages: list[dict], changes: list[dict]) -> None:
    """The question box, Claude's answer, and the messages the answer came from."""
    answer_key = f"answer_{order['order_id']}"
    with st.form(f"ask_form_{order['order_id']}", border=False):
        question = st.text_input("Question", key=f"question_{order['order_id']}",
                                 placeholder="e.g. What did they say about the handles?")
        asked = st.form_submit_button("Ask", key="ask", icon=":material/question_answer:")
    if asked and question.strip():
        try:
            with st.spinner("Reading the order's messages…"):
                st.session_state[answer_key] = ask_order(question, order, items, messages, changes)
        except AIError as error:
            st.warning(f"Claude couldn't answer just now: {error}")
    elif asked:
        st.warning("Type a question first.")
    answer = st.session_state.get(answer_key)
    if answer is None:
        return
    if not answer.found_in_data:
        st.info("I couldn't find that in this order's messages.")
        return
    st.text(answer.answer)
    by_id = {message["message_id"]: message for message in messages}
    for message_id in answer.message_ids:
        message = by_id.get(message_id)
        if message:  # skip one moved to another order since the question was asked
            st.caption(f"From message {message_id} · {message['received_at']} · {channel_name(message['channel'])}")
            st.text(message["body"])


# --- The page ----------------------------------------------------------------------------------

reviewer = page_setup("Orders", ":material/receipt_long:")
page_header("Orders", "One order at a time: what's confirmed, what's still missing, the quote and the chase.")
show_flash()

sheet = store()
orders = [row for row in sheet.read("Orders") if row["order_id"]]  # skip half-typed rows with no ID
customers = {row["customer_id"]: row for row in sheet.read("Customers")}
order_id = st.query_params.get("order", "").strip().upper()
order = next((row for row in orders if row["order_id"] == order_id), None)

show_finder(orders, customers, expanded=order is None)
if order_id and order is None:
    st.warning("There's no order with that number in the Sheet. Search for it above.")
if order is None:
    st.stop()

# Read each tab once, then keep this order's rows. Drafts with a blank order_id
# belong to new enquiries nobody has approved yet, so they never match here.
items = [row for row in sheet.read("OrderItems") if row["order_id"] == order_id]
pending = [row for row in sheet.read("Suggestions") if row["order_id"] == order_id and row["state"] == "pending"]
adjustments = [row for row in sheet.read("OrderAdjustments") if row["order_id"] == order_id]
drafts = [row for row in sheet.read("Drafts") if row["order_id"] == order_id]
changes = [row for row in sheet.read("SpecChanges") if row["order_id"] == order_id]
messages = sorted((row for row in sheet.read("Inbox") if row["matched_order_id"] == order_id),
                  key=lambda row: (row["received_at"], row["message_id"]))  # oldest first
partners = {row["partner_id"]: row["name"] for row in sheet.read("Partners")}
customer = customers.get(order["customer_id"], {})
needed = still_needed(items, pending)

show_header(order, customer, partners.get(order["partner_id"], order["partner_id"]), items)
spec_col, chase_col = st.columns([3, 2], gap="medium")
with spec_col:
    show_items(items, pending)
    show_still_needed(needed, items)
with chase_col:
    show_chase(order, customer, items, needed, messages, drafts)
quote_col, ask_col = st.columns([3, 2], gap="medium")  # medium: room for the quote table
with quote_col:
    show_quote(order, items, adjustments)
    show_adjustments(order_id, adjustments, reviewer)
with ask_col:
    show_ask(order, items, messages, changes)
show_timeline(messages, changes)
