"""Inbox & approvals: Claude's reading of each new message, checked by the rules, waiting for a person.

The trust rule on screen: every suggestion shows the customer's own words and
the rule checks, and nothing reaches an order until someone clicks Approve.
"""

import json
from datetime import datetime

import streamlit as st

from common import (chips_markdown, flash, highlight_quotes, order_link, page_header, page_setup, plain, recent_urgent,
                    show_flash, store, urgent_reason)
from orderdesk.config import today
from orderdesk.ai.client import AIError, estimated_cost_gbp
from orderdesk.pipeline import ChangedInSheet, ProcessOutcome, approve, approve_all_safe, process_new_messages, reject
from orderdesk.schema import CLOSED_STATUSES
from orderdesk.store.base import RowNotFound

AUTO_PROCESS_SECONDS = 120
CHANNEL_ICONS = {"email": ":material/mail:", "whatsapp": ":material/chat:", "instagram": ":material/photo_camera:",
                 "phone_note": ":material/call:"}
FIELD_NAMES = {"product": "Product", "width_mm": "Width (mm)", "depth_mm": "Depth (mm)", "height_mm": "Height (mm)",
               "paint_colour": "Paint colour", "stone_top": "Stone top", "basin": "Basin", "taps": "Taps",
               "waste": "Waste", "handles": "Handles"}
DECISIONS = {"existing_order": "matched to {order}", "new_enquiry": "new enquiry", "not_an_order": "not about an order",
             "unsure": "a person needs to pick the order", "skipped": "already read"}
EDITABLE = ("field_update", "new_item")  # the kinds where a person may correct the value before approving


# --- Reading new messages ---------------------------------------------------------------------

def describe(outcome: ProcessOutcome) -> str:
    """One line of the processing log, in plain words."""
    if outcome.decision == "error":
        return f"{outcome.message_id}: couldn't read it. {outcome.error}"
    what = DECISIONS.get(outcome.decision, outcome.decision).format(order=outcome.order_id)
    line = f"{outcome.message_id}: {what}, {outcome.suggestions} suggestions"
    if outcome.draft_id:
        line += ", chase message drafted"
    if outcome.error:
        line += f" ({outcome.error})"  # e.g. the chase draft failed but the suggestions were saved
    return line


def remember_run(outcomes: list[ProcessOutcome]) -> None:
    """Keep the log of the last run, to show after the page redraws."""
    st.session_state["process_log"] = (datetime.now().strftime("%H:%M"), [describe(o) for o in outcomes])


def run_processing() -> None:
    """Read every new message now, with a progress bar and a running log."""
    progress = st.progress(0.0, text="Reading new messages…")
    log = st.container()

    def on_progress(number: int, total: int, outcome: ProcessOutcome) -> None:
        progress.progress(number / total, text=f"Read {number} of {total}")
        log.caption(describe(outcome))

    remember_run(process_new_messages(store(), on_progress))
    st.rerun()  # redraw the page so the new suggestions appear


@st.fragment(run_every=AUTO_PROCESS_SECONDS)
def auto_process() -> None:
    """Every 2 minutes, while the toggle is on, read any new messages.

    Off by default, because each message read costs a little. Only this small
    part of the page reruns on the timer, so a person mid-approval isn't disturbed
    unless there was something new to read.
    """
    if not st.session_state.get("auto_process"):
        return
    st.caption(f"Last automatic run: {st.session_state.get('auto_last_run', 'not yet')}")
    if not any(row["processed"] == "no" for row in store().read("Inbox")):
        return
    outcomes = process_new_messages(store())
    st.session_state["auto_last_run"] = datetime.now().strftime("%H:%M")
    remember_run(outcomes)
    st.rerun()  # the whole page, so the new suggestions appear


def show_last_run() -> None:
    if "process_log" in st.session_state:
        time, lines = st.session_state["process_log"]
        with st.expander(f"Last run at {time}: {len(lines)} messages read"):
            for line in lines:
                st.caption(line)


# --- A person decides -------------------------------------------------------------------------

def try_decision(action, *args, **kwargs) -> bool:
    """Run approve/reject/approve_all_safe; on a known problem, say why in plain words.

    Returns True if it worked. Problems are shown where the person clicked, never as a traceback.
    """
    try:
        action(*args, **kwargs)
        return True
    except ChangedInSheet as error:
        st.warning(f"Not saved: {plain(error)}. Someone edited the Sheet after this was suggested, "
                   "and their edit wins. Check the order, then decide again.")
    except RowNotFound:
        st.warning("Not saved: the order or item this belongs to is no longer in the Sheet.")
    except ValueError as error:
        st.warning(f"Not saved: {plain(error)}")  # the error may quote a value typed by a person
    except AIError as error:
        st.error(f"Claude couldn't read the message for that order: {error}")
    return False


def done(text: str) -> None:
    """After a decision: show what happened, and redraw so the decided row disappears."""
    flash("success", text)
    st.rerun()


def approve_safe_ones(message_id: str, reviewer: str) -> None:
    """Approve the message's safe changes, and keep a note of how many to show after the redraw."""
    count = approve_all_safe(store(), message_id, reviewer)
    if count:
        flash("success", f"Approved {count} safe changes.")
    else:
        flash("warning", "None of these is safe to approve in one go: please look at each one.")


def decision_buttons(suggestion: dict, reviewer: str, approve_label: str = "Approve",
                     edited_value: str | None = None, not_yet: str | None = None) -> None:
    """Approve / Edit / Reject for one suggestion. Edit appears only where the value may be corrected.

    `not_yet` is the reason Approve can't be pressed yet (it is greyed out, and the reason shows on hover).
    """
    sid = suggestion["suggestion_id"]
    buttons = st.container(horizontal=True)  # the buttons side by side, Approve (scarlet) first
    if suggestion["type"] == "new_item_field":
        not_yet = "Approve the new item first"
    if buttons.button(approve_label, key=f"approve_{sid}", type="primary", disabled=not_yet is not None,
                      help=not_yet, icon=":material/check:"):
        if try_decision(approve, store(), sid, reviewer, edited_value=edited_value):
            done(f"Approved by {reviewer}.")
    if suggestion["type"] in EDITABLE and buttons.button("Edit", key=f"edit_{sid}", icon=":material/edit:"):
        st.session_state[f"editing_{sid}"] = True
    if buttons.button("Reject", key=f"reject_{sid}", icon=":material/close:"):
        if try_decision(reject, store(), sid, reviewer):
            done(f"Rejected by {reviewer}.")

    if st.session_state.get(f"editing_{sid}"):
        new_value = st.text_input("Correct value", value=suggestion["value"], key=f"edited_{sid}")
        edit_buttons = st.container(horizontal=True)
        if edit_buttons.button("Save", key=f"save_{sid}", type="primary"):
            if try_decision(approve, store(), sid, reviewer, edited_value=new_value):
                st.session_state.pop(f"editing_{sid}")
                done(f"Saved {new_value!r}, approved by {reviewer}.")
        if edit_buttons.button("Cancel", key=f"cancel_{sid}"):
            st.session_state.pop(f"editing_{sid}")
            st.rerun()


# --- One suggestion, by kind ------------------------------------------------------------------

def readable_note(note: str) -> str:
    """The suggestion's note without the internal 'ref=1' that ties new items to their details."""
    return "; ".join(part for part in note.split("; ") if part and not part.startswith("ref="))


def show_change(suggestion: dict, reviewer: str) -> None:
    """A field change or a new item: what changes, the three checks, and the buttons."""
    field = FIELD_NAMES.get(suggestion["field"], suggestion["field"])
    if suggestion["type"] == "field_update":
        where = f"Item {suggestion['item_no']}"
    elif suggestion["type"] == "new_item":
        where = "New item"
    else:
        where = "Detail for a new item"
    st.markdown(f"**{where} · {field}**")
    st.text(f"{suggestion['old_value'] or 'blank'} → {suggestion['value']}")
    st.markdown(chips_markdown(suggestion))
    if suggestion["quote"]:
        st.caption(f"Customer wrote: \"{plain(suggestion['quote'])}\"")
    if readable_note(suggestion["note"]):
        st.caption(plain(readable_note(suggestion["note"])))
    decision_buttons(suggestion, reviewer)


def show_new_enquiry(suggestion: dict, reviewer: str) -> None:
    """Someone new: their contact details, and a button to create the customer and order."""
    st.markdown("**New enquiry**: create a customer and an order?")
    try:
        details = json.loads(suggestion["value"] or "{}")
    except ValueError:
        details = {"details": suggestion["value"]}  # hand-edited in the Sheet: show it as it is
    for label, key in [("Name", "name"), ("Email", "email"), ("Phone", "phone"), ("Instagram", "instagram"),
                       ("Postcode", "postcode"), ("Sent from", "sender"), ("Details", "details")]:
        if details.get(key):
            st.text(f"{label}: {details[key]}")
    decision_buttons(suggestion, reviewer, approve_label="Create")


def show_link_sender(suggestion: dict, reviewer: str) -> None:
    st.markdown("**New contact detail**")
    st.text(f"Save {suggestion['value']} on this customer?")
    st.caption(plain(suggestion["note"]))
    decision_buttons(suggestion, reviewer, approve_label="Save contact")


def show_not_an_order(suggestion: dict, reviewer: str) -> None:
    st.markdown("**Not about an order**, Claude thinks")
    st.caption(plain(suggestion["note"]))
    decision_buttons(suggestion, reviewer, approve_label="Agree")


def show_pick_order(suggestion: dict, reviewer: str, open_orders: list[dict], names: dict[str, str]) -> None:
    """Claude couldn't tell which order this is about: a person picks, then Claude reads it for that order."""
    st.markdown("**Which order is this about?**")
    st.caption(plain(suggestion["note"]))
    labels = {order["order_id"]: f"{order['order_id']} · {names.get(order['customer_id'], '?')} · {order['project_name']}"
              for order in open_orders}
    chosen = st.selectbox("Order", list(labels), index=None, format_func=labels.get,
                          placeholder="Choose the order", key=f"order_for_{suggestion['suggestion_id']}")
    if chosen is None:
        st.caption("Choose the order, then press Read it for this order.")
    decision_buttons(suggestion, reviewer, approve_label="Read it for this order", edited_value=chosen,
                     not_yet="Choose the order first" if chosen is None else None)


def show_suggestion(suggestion: dict, reviewer: str, open_orders: list[dict], names: dict[str, str]) -> None:
    kind = suggestion["type"]
    if kind == "new_enquiry":
        show_new_enquiry(suggestion, reviewer)
    elif kind == "link_sender":
        show_link_sender(suggestion, reviewer)
    elif kind == "not_an_order":
        show_not_an_order(suggestion, reviewer)
    elif kind == "pick_order":
        show_pick_order(suggestion, reviewer, open_orders, names)
    else:
        show_change(suggestion, reviewer)


# --- One message, and the page ----------------------------------------------------------------

def message_label(message: dict, what: str) -> str:
    """The expander title: who, when, and what's waiting. The sender is customer text, so it goes through plain()."""
    urgent = " · Urgent" if urgent_reason(message["note"]) is not None else ""
    return f"{plain(message['sender_name'] or message['sender'])} · {message['received_at']} · {what}{urgent}"


def show_message_text(message: dict, quotes: list[str]) -> None:
    """The customer's message as they wrote it, with the quotes Claude relied on highlighted."""
    st.caption(f"{plain(message['channel'])} from {plain(message['sender'])}")
    with st.container(border=True):  # the message itself, set apart like a letter
        if message["subject"]:
            st.markdown(f"**{plain(message['subject'])}**")
        # st.html, not st.markdown: highlight_quotes has escaped the customer's text,
        # and st.html applies no Markdown, so links, images and $maths$ stay plain text.
        st.html(highlight_quotes(message["body"], quotes))
    if urgent_reason(message["note"]) is not None:
        st.error(plain(message["note"]))
    elif message["note"]:
        st.info(plain(message["note"]))
    if message["matched_order_id"]:
        order_link(message["matched_order_id"])


def show_message(message: dict, suggestions: list[dict], reviewer: str, open_orders: list[dict],
                 names: dict[str, str], expanded: bool) -> None:
    """The message on the left (quotes highlighted), its suggestions on the right."""
    label = message_label(message, f"{len(suggestions)} to review")
    with st.expander(label, expanded=expanded, icon=CHANNEL_ICONS.get(message["channel"], ":material/inbox:")):
        left, right = st.columns([3, 4], gap="large")
        with left:
            show_message_text(message, [row["quote"] for row in suggestions])
        with right:
            if any(row["type"] == "field_update" for row in suggestions):
                if st.button("Approve all safe ones", key=f"approve_all_{message['message_id']}",
                             icon=":material/done_all:",
                             help="Only changes where Claude is sure, the value passes the catalogue check "
                                  "and the customer's words were found in the message."):
                    if try_decision(approve_safe_ones, message["message_id"], reviewer):
                        st.rerun()
            for suggestion in suggestions:
                with st.container(border=True):  # one card per suggestion, with its own buttons
                    show_suggestion(suggestion, reviewer, open_orders, names)


def show_errors(messages: list[dict]) -> None:
    """Messages Claude couldn't read, with the reason and a way to try again."""
    if not messages:
        return
    st.subheader("Couldn't read these messages")
    for message in messages:
        text_col, button_col = st.container(border=True).columns([5, 1], vertical_alignment="center")
        text_col.markdown(f"**{plain(message['sender_name'] or message['sender'])}** · {message['received_at']}")
        text_col.caption(plain(message["note"]))
        if button_col.button("Retry", key=f"retry_{message['message_id']}"):
            # Back to "no" so the next run reads it again; the old error note no longer applies.
            if try_decision(store().update, "Inbox", {"message_id": message["message_id"]},
                            {"processed": "no", "note": ""}):
                done("It will be read again with the next new messages.")


def show_urgent_without_suggestions(messages: list[dict], drafts: list[dict]) -> None:
    """Urgent messages with nothing to approve (a complaint, a deadline), with any reply Claude drafted.

    Why: these change no field, so they have no suggestions, but a person must still see them.
    """
    if not messages:
        return
    st.subheader("Urgent, nothing to approve")
    for message in messages:
        with st.expander(message_label(message, "nothing to approve"), expanded=True,
                         icon=CHANNEL_ICONS.get(message["channel"], ":material/inbox:")):
            left, right = st.columns([3, 4], gap="large")
            with left:
                show_message_text(message, [])
            with right:
                its_drafts = [row for row in drafts if row["message_id"] == message["message_id"]]
                if its_drafts:
                    st.markdown("**Drafted reply**")
                    st.text(its_drafts[-1]["body"])
                    st.caption("Check it and send it from the order's page.")
                else:
                    st.caption("No reply drafted.")


reviewer = page_setup("Inbox & approvals", ":material/inbox:")
page_header("Inbox & approvals", "Claude reads each new message and suggests changes. The rules check them, "
                                 "and nothing reaches an order until someone approves it.")
show_flash()

sheet = store()
inbox = sheet.read("Inbox")
new_count = sum(1 for row in inbox if row["processed"] == "no")

count_col, process_col, auto_col = st.container(border=True).columns([1, 2, 2], vertical_alignment="center")
count_col.metric("New messages", new_count)
with process_col:
    if st.button("Process new messages", key="process", type="primary", disabled=new_count == 0,
                 icon=":material/auto_awesome:"):
        run_processing()
    st.caption(f"AI cost this session: about £{estimated_cost_gbp():.2f} (estimate)")
with auto_col:
    st.toggle("Auto-process new messages every 2 minutes", key="auto_process", wrap=True)  # wrap, not cut off
    auto_process()
show_last_run()

show_errors([row for row in inbox if row["processed"] == "error"])

pending = [row for row in sheet.read("Suggestions") if row["state"] == "pending"]
has_pending = {row["message_id"] for row in pending}
show_urgent_without_suggestions([row for row in recent_urgent(inbox, today()) if row["message_id"] not in has_pending],
                                sheet.read("Drafts"))

orders = sheet.read("Orders")
names = {row["customer_id"]: row["name"] for row in sheet.read("Customers")}
open_orders = [order for order in orders if order["status"] not in CLOSED_STATUSES]

st.subheader("Waiting for approval")
waiting = sorted((row for row in inbox if row["message_id"] in has_pending),
                 key=lambda row: (row["received_at"], row["message_id"]), reverse=True)
if not waiting:
    st.caption("Nothing waiting for approval. New messages appear here once they have been read.")
for number, message in enumerate(waiting):
    its_suggestions = [row for row in pending if row["message_id"] == message["message_id"]]
    show_message(message, its_suggestions, reviewer, open_orders, names, expanded=number == 0)
