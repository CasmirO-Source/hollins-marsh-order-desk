"""The inbox pipeline: the heart of Order Desk.

Each new customer message becomes pending suggestions (checked by fixed rules)
and, when the order still needs details, a draft chase message. Nothing the AI
found reaches an order until a person approves it, and `approve` is the only
code that writes AI-found data into the Sheet.

The trust rule, in code:
- AI reads and drafts: `match_message`, `extract_spec`, `draft_chase`.
- Fixed rules check facts: `check_value` (catalogue, measurements) and
  `quote_in_message` (did the customer really say it?).
- A person approves: `approve`, `reject`, `approve_all_safe`.
"""

import html
import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from orderdesk.ai.client import AIError
from orderdesk.ai.draft import draft_chase
from orderdesk.ai.extract import extract_spec
from orderdesk.ai.match import CONTACT_COLUMNS, match_message, normalise_sender
from orderdesk.ai.schemas import ExtractResult, FieldFinding, NewItem
from orderdesk.config import today
from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.spec import check_value, field_states, missing_fields, quote_in_message
from orderdesk.schema import STATUSES
from orderdesk.store.base import RowNotFound, StaleWrite, Store

RECENT_MESSAGES = 5  # how many earlier messages on the order Claude sees as background

# While an order is in one of these, the spec is still being agreed.
SPEC_STATUSES = ("Enquiry", "Spec in progress", "Awaiting customer")

# Which Customers column a sender belongs in, by the channel the message came in on.
CHANNEL_COLUMN = {"email": "email", "whatsapp": "whatsapp", "instagram": "instagram", "phone_note": "phone", "phone": "phone"}


@dataclass
class ProcessOutcome:
    """What happened to one message, for the progress display."""
    message_id: str
    decision: str  # existing_order / new_enquiry / not_an_order / unsure, or error / skipped
    order_id: str | None
    suggestions: int
    draft_id: str | None
    error: str | None


class ChangedInSheet(Exception):
    """Someone edited the Sheet after the suggestion was made, so it was not written."""

    def __init__(self, field: str, expected, actual):
        self.field = field
        self.expected = expected
        self.actual = actual
        super().__init__(f"{field} was changed in the Sheet (now: {_as_text(actual) or 'blank'})")


# --- Reading new messages ---------------------------------------------------------

def process_new_messages(store: Store,
                         on_progress: Callable[[int, int, ProcessOutcome], None] | None = None) -> list[ProcessOutcome]:
    """Process every unprocessed message, oldest first. One failure never stops the batch."""
    waiting = [message for message in store.read("Inbox") if message["processed"] == "no"]
    waiting.sort(key=lambda message: (message["received_at"], message["message_id"]))
    outcomes = []
    for number, message in enumerate(waiting, start=1):
        outcome = _process_safely(store, message["message_id"])
        outcomes.append(outcome)
        if on_progress:
            on_progress(number, len(waiting), outcome)
    return outcomes


def _process_safely(store: Store, message_id: str) -> ProcessOutcome:
    """Claude failures are handled inside process_message. This also catches anything
    unexpected (a bug, an odd hand-typed row), so one bad message can't block the inbox:
    it is marked "error" with a note and the batch moves on."""
    try:
        return process_message(store, message_id)
    except Exception as error:
        note = f"Unexpected problem: {error}"
        try:
            _update_message(store, message_id, {"processed": "error", "note": note})
        except Exception as mark_error:
            # Marking it failed too (say, Google's rate limit). The message stays
            # unprocessed, so it is simply tried again on the next run.
            note += f" (could not mark it in the Sheet either: {mark_error})"
        return ProcessOutcome(message_id, "error", None, 0, None, note)


@dataclass
class _Reading:
    """What reading one message produced (used inside this module only)."""
    suggestions: int = 0
    draft_id: str | None = None
    draft_error: str | None = None
    urgent_reason: str | None = None  # set when the customer says something is urgent


def process_message(store: Store, message_id: str) -> ProcessOutcome:
    """Turn one message into pending suggestions (and maybe a draft). Writes no order data."""
    message = _find(store, "Inbox", "message_id", message_id)
    if message["processed"] == "yes":
        return ProcessOutcome(message_id, "skipped", message["matched_order_id"] or None, 0, None, "Already processed")
    if _saved_suggestions(store, message_id):
        return _finish_half_done(store, message)
    try:
        return _read_message(store, message)
    except AIError as error:
        # Claude failed (no credentials, no internet, a refusal...). Suggestions are
        # only saved after Claude has answered, so none exist for this message and
        # it can simply be tried again.
        note = str(error)
        _update_message(store, message_id, {"processed": "error", "note": note})
        return ProcessOutcome(message_id, "error", None, 0, None, note)


def _finish_half_done(store: Store, message: dict) -> ProcessOutcome:
    """An earlier try saved this message's suggestions, then failed before finishing
    (say, while saving the draft). Reading it again would save every suggestion twice,
    and approving both copies would add two items, or two customers. So keep what was
    saved, mark the message processed and say what is missing."""
    note = f"Suggestions already saved; draft not made: {message['note'] or 'unknown problem'}"
    _update_message(store, message["message_id"], {"processed": "yes", "note": note})
    return ProcessOutcome(message["message_id"], "skipped", message["matched_order_id"] or None, 0, None, note)


def _read_message(store: Store, message: dict) -> ProcessOutcome:
    """Match the message to an order, then suggest what the message means for it."""
    match = match_message(message, store.read("Customers"), store.read("Orders"))
    _update_message(store, message["message_id"], {"matched_order_id": match.order_id or ""})

    if match.decision == "existing_order":
        reading = _suggest_for_order(store, message, match.order_id)
    elif match.decision == "new_enquiry":
        reading = _suggest_new_enquiry(store, message)
    elif match.decision == "not_an_order":
        reading = _Reading(_add_suggestions(store, [_suggestion(message, "not_an_order", note=match.reason)]))
    else:  # unsure: a person picks the order, and then the message is read for it
        reading = _Reading(_add_suggestions(store, [_suggestion(message, "pick_order", note=match.reason)]))

    _update_message(store, message["message_id"], {"processed": "yes", "note": _inbox_note(message, reading)})
    return ProcessOutcome(message["message_id"], match.decision, match.order_id,
                          reading.suggestions, reading.draft_id, reading.draft_error)


def _suggest_for_order(store: Store, message: dict, order_id: str) -> _Reading:
    """Read a message about a known order: save suggestions, then draft a chase if needed.

    Used for matched messages and again when a person picks the order for an unsure one.
    """
    order = _find(store, "Orders", "order_id", order_id)
    items = [item for item in store.read("OrderItems") if item["order_id"] == order_id]
    customer = _find_or_blank(store, "Customers", "customer_id", order["customer_id"])
    catalogue = _catalogue(store)
    recent = _recent_messages(store, message, order_id)
    result = extract_spec(message, order, items, recent, catalogue)  # may raise AIError: nothing saved yet

    rows = _new_item_rows(message, result.new_items, catalogue, order_id)
    rows += _finding_rows(message, result.findings, result.new_items, catalogue, order_id, items)
    if _should_link_sender(message, customer, store.read("Customers")):
        # Someone wrote from a number or address we don't have. Offer to save it
        # on the customer, so next time the match is instant.
        rows.append(_suggestion(message, "link_sender", order_id=order_id, value=message["sender"],
                                note=f"Save as a contact for customer {order['customer_id']}"))
    reading = _Reading(_add_suggestions(store, rows), urgent_reason=_urgent_reason(result))

    missing = _still_missing(store, order_id, items, rows)
    reading.draft_id, reading.draft_error = _draft_if_needed(
        store, message, order, customer, items, missing, result.customer_questions, catalogue, recent)
    return reading


def _suggest_new_enquiry(store: Store, message: dict) -> _Reading:
    """Suggest a new customer and order, plus the items and details the message gives."""
    catalogue = _catalogue(store)
    result = extract_spec(message, None, [], [], catalogue)  # may raise AIError: nothing saved yet

    details = result.contact.model_dump() if result.contact else {}
    details["sender"] = message["sender"]
    # In a new enquiry every detail belongs to a new item. A finding with no item
    # ref has nothing to attach to, so it is left out rather than saved as an orphan.
    findings = [finding for finding in result.findings if finding.new_item_ref is not None]
    rows = [_suggestion(message, "new_enquiry", value=json.dumps(details))]
    rows += _new_item_rows(message, result.new_items, catalogue, order_id="")
    rows += _finding_rows(message, findings, result.new_items, catalogue, order_id="", items=[])
    reading = _Reading(_add_suggestions(store, rows), urgent_reason=_urgent_reason(result))

    # The reply can be drafted now, so it is ready when the enquiry is approved.
    # There is no order yet: approving the enquiry fills in the draft's order.
    customer = {"name": details.get("name") or message["sender_name"]}
    missing = _still_missing(store, "", [], rows)
    reading.draft_id, reading.draft_error = _draft_if_needed(
        store, message, {}, customer, [], missing, result.customer_questions, catalogue, [])
    return reading


def _urgent_reason(result: ExtractResult) -> str | None:
    if not result.urgent:
        return None
    return result.urgent_reason or "see the message"


def _inbox_note(message: dict, reading: _Reading) -> str:
    """The Inbox note after reading: URGENT first, then a draft problem, then any
    note already there. An old error note is dropped, because the retry worked."""
    parts = []
    if reading.urgent_reason is not None:
        parts.append(f"URGENT: {reading.urgent_reason}")
    if reading.draft_error:
        parts.append(reading.draft_error)
    if message["note"] and message["processed"] != "error":
        parts.append(message["note"])
    return " | ".join(parts)


# --- Building suggestion rows (one small function per kind) -------------------------

def _suggestion(message: dict, kind: str, **fields) -> dict:
    """A new pending Suggestions row for this message. Its ID is added when it is saved."""
    return {"message_id": message["message_id"], "type": kind, "state": "pending", **fields}


def _finding_rows(message: dict, findings: list[FieldFinding], new_items: list[NewItem], catalogue: Catalogue,
                  order_id: str, items: list[dict]) -> list[dict]:
    """One row per finding, skipping findings that would change nothing."""
    rows = []
    for finding in findings:
        row = _finding_row(message, finding, new_items, catalogue, order_id, items)
        if row is not None:
            rows.append(row)
    return rows


def _finding_row(message: dict, finding: FieldFinding, new_items: list[NewItem], catalogue: Catalogue,
                 order_id: str, items: list[dict]) -> dict | None:
    """One finding as a suggestion, checked by the fixed rules. None if the Sheet already says it."""
    check = check_value(catalogue, finding.field, finding.value)
    # The rules give the catalogue spelling or millimetres. If they can't place
    # the value, keep the customer's own words so a person can look at them.
    value = _as_text(check.value) if check.value is not None else finding.value
    notes = [check.note] if check.note else []

    if finding.new_item_ref is not None:
        # A detail of an item that doesn't exist yet: it gets an item number when
        # the new item is approved, and "ref=<n>" ties the two together until then.
        kind, item_no = "new_item_field", None
        notes.insert(0, _ref_note(finding.new_item_ref))
        current = _new_item_value(finding, new_items, catalogue)
    else:
        kind, item_no = "field_update", finding.item_no
        item = _item_with_number(items, finding.item_no)
        if item is None:
            notes.append("This item is not on the order")
        current = _as_text(item.get(finding.field)) if item else ""

    if value == current:
        return None
    return _suggestion(
        message, kind, order_id=order_id, item_no=item_no, field=finding.field, value=value,
        old_value=current, confidence=finding.confidence, catalogue_check=check.status,
        note="; ".join(notes), **_quote_fields(finding.quote, message),
    )


def _new_item_rows(message: dict, new_items: list[NewItem], catalogue: Catalogue, order_id: str) -> list[dict]:
    """One row per new item the customer asked for. Its item number is given at approval."""
    rows = []
    for new_item in new_items:
        check = check_value(catalogue, "product", new_item.product)
        notes = [_ref_note(new_item.ref)] + ([check.note] if check.note else [])
        rows.append(_suggestion(
            message, "new_item", order_id=order_id, field="product",
            value=_product_name(new_item, catalogue), catalogue_check=check.status,
            note="; ".join(notes), **_quote_fields(new_item.quote, message),
        ))
    return rows


def _quote_fields(quote: str, message: dict) -> dict:
    """The quote, and whether the customer really wrote it.

    Message bodies reach Claude with &, < and > escaped (see render_messages),
    so Claude may quote "Farrow &amp; Ball". Unescape before checking and saving.
    """
    quote = html.unescape(quote)
    return {"quote": quote, "quote_ok": "yes" if quote_in_message(quote, message["body"]) else "no"}


def _product_name(new_item: NewItem, catalogue: Catalogue) -> str:
    """The new item's product under its catalogue name, or as the customer wrote it."""
    check = check_value(catalogue, "product", new_item.product)
    return check.value if check.value is not None else new_item.product


def _new_item_value(finding: FieldFinding, new_items: list[NewItem], catalogue: Catalogue) -> str:
    """What a new item will hold for this field: only its product is filled in at first."""
    if finding.field != "product":
        return ""
    for new_item in new_items:
        if new_item.ref == finding.new_item_ref:
            return _product_name(new_item, catalogue)
    return ""


def _ref_note(ref: int) -> str:
    return f"ref={ref}"


def _ref_of(note: str) -> int | None:
    """The new-item ref number written in a suggestion's note, if any."""
    found = re.search(r"\bref=(\d+)", note or "")
    return int(found.group(1)) if found else None


def _customer_with_sender(sender: str, customers: list[dict]) -> dict | None:
    """The customer whose contact details include this sender, if any.

    Uses the same standard form as matching, so "+44 7700 900123" equals "07700900123".
    """
    wanted = normalise_sender(sender)
    if not wanted:
        return None
    for customer in customers:
        if any(normalise_sender(customer.get(column, "")) == wanted for column in CONTACT_COLUMNS):
            return customer
    return None


def _should_link_sender(message: dict, customer: dict, customers: list[dict]) -> bool:
    """Offer to save the sender when no customer has it yet and the customer's
    cell for this channel is empty. A filled-in contact is never replaced."""
    column = CHANNEL_COLUMN.get(message["channel"])
    if not normalise_sender(message["sender"]) or column is None or customer.get(column):
        return False
    return _customer_with_sender(message["sender"], customers) is None


def _add_suggestions(store: Store, rows: list[dict]) -> int:
    """Give each row the next S- ID and save them all in one append."""
    if not rows:
        return 0
    first = int(store.next_id("Suggestions", "suggestion_id", "S-", 5).removeprefix("S-"))
    for offset, row in enumerate(rows):
        row["suggestion_id"] = f"S-{first + offset:05d}"
    store.append("Suggestions", rows)
    return len(rows)


# --- Chase drafts ---------------------------------------------------------------------

def _draft_if_needed(store: Store, message: dict, order: dict, customer: dict, items: list[dict],
                     missing: dict[int, list[str]], questions: list[str], catalogue: Catalogue,
                     recent: list[dict]) -> tuple[str | None, str | None]:
    """Draft a chase if the order still needs details or the customer asked us something.

    Returns (draft id, error text). At most one draft per message. `order` is
    empty for a new enquiry, which has no order yet.
    """
    if not missing and not questions:
        return None, None
    # On an existing order the writer may be someone else (a partner, a builder), so
    # the reply goes to them. A new enquiry's writer is the new customer.
    reply_to = message["sender_name"] if order else ""
    try:
        body = draft_chase(order, customer, items, missing, questions,
                           message["channel"], recent + [message], catalogue, reply_to=reply_to)
    except AIError as error:
        # The suggestions are already saved and still good, so the message counts
        # as processed. The error goes in the Inbox note so a person sees why
        # there is no draft (and can write one by hand).
        return None, str(error)

    draft_id = store.next_id("Drafts", "draft_id", "D-", 5)
    store.append("Drafts", [{
        "draft_id": draft_id, "order_id": order.get("order_id", ""), "message_id": message["message_id"],
        "channel": message["channel"], "body": body, "created_at": _now(), "state": "draft",
    }])
    return draft_id, None


def _still_missing(store: Store, order_id: str, items: list[dict], new_rows: list[dict]) -> dict[int, list[str]]:
    """Required details each item still lacks, not counting ones waiting for approval.

    Why: the chase must never ask for something the customer has just told us.
    But only an answer that passed the catalogue check counts: a colour we don't
    make can't be approved, so the chase still asks (and offers our colours).
    New items the customer asked for are included under the number they will get.
    """
    pending = [row for row in store.read("Suggestions")
               if row["order_id"] == order_id and row["state"] == "pending" and row["type"] == "field_update"
               and row["catalogue_check"] == "ok"]
    missing = {}
    for item in items:
        waiting = [row for row in pending if row["item_no"] == item["item_no"]]
        missing[item["item_no"]] = _missing_now(item, waiting)

    item_no = _next_item_no(items)
    for new_item in [row for row in new_rows if row["type"] == "new_item"]:
        ref = _ref_of(new_item["note"])
        waiting = [row for row in new_rows if row["type"] == "new_item_field" and _ref_of(row["note"]) == ref
                   and row["catalogue_check"] == "ok"]
        missing[item_no] = _missing_now({"product": new_item["value"]}, waiting)
        item_no += 1
    return {number: fields for number, fields in missing.items() if fields}


def _missing_now(item: dict, waiting: list[dict]) -> list[str]:
    return [field for field, state in field_states(item, waiting).items() if state == "missing"]


# --- A person approves or rejects ---------------------------------------------------

def approve(store: Store, suggestion_id: str, reviewer: str, edited_value: str | None = None) -> None:
    """A person accepts a suggestion. This is the only path that writes AI-found data to the Sheet.

    `edited_value` lets the person correct the value first (field changes and
    new items), or names the chosen order for a pick_order suggestion.

    Callers must handle:
    - ValueError: not pending, a value the rules refuse, a step taken out of order,
      or a new enquiry from someone who is already a customer.
    - ChangedInSheet: the cell was edited by hand since; the suggestion stays pending.
    - RowNotFound: the item, order or message has gone from the Sheet.
    - AIError: picking an order re-reads the message and Claude failed; still pending.
    """
    suggestion = _pending_suggestion(store, suggestion_id)
    kind = suggestion["type"]
    if edited_value is not None and kind not in ("field_update", "new_item", "pick_order"):
        raise ValueError(f"A {kind} suggestion can't be edited, only approved or rejected")

    if kind == "field_update":
        _approve_field_update(store, suggestion, reviewer, edited_value)
    elif kind == "new_item":
        _approve_new_item(store, suggestion, reviewer, edited_value)
    elif kind == "new_item_field":
        raise ValueError("Approve the new item first: this detail belongs to it")
    elif kind == "new_enquiry":
        _approve_new_enquiry(store, suggestion)
    elif kind == "link_sender":
        _approve_link_sender(store, suggestion)
    elif kind == "pick_order":
        _approve_pick_order(store, suggestion, edited_value)
    elif kind != "not_an_order":  # not_an_order needs nothing written, just the state below
        raise ValueError(f"Unknown suggestion type {kind!r}")

    # "edited" records that the person changed the AI's value. Picking an order
    # always names one, so it counts as a plain approval.
    edited = edited_value is not None and kind != "pick_order"
    _mark_reviewed(store, suggestion_id, "edited" if edited else "approved", reviewer)


def reject(store: Store, suggestion_id: str, reviewer: str) -> None:
    """A person turns a suggestion down. Nothing is written except its state."""
    suggestion = _pending_suggestion(store, suggestion_id)
    _mark_reviewed(store, suggestion_id, "rejected", reviewer)
    # Rejecting an enquiry or a new item also rejects the details that hang off it:
    # they could never be approved, and would sit in the queue for ever.
    for dependant in _dependants(store, suggestion):
        _mark_reviewed(store, dependant["suggestion_id"], "rejected", reviewer)


def approve_all_safe(store: Store, message_id: str, reviewer: str) -> int:
    """Approve the message's field changes that every check agrees on; return how many.

    The person still clicks the button. "Safe" means Claude was sure, the value is
    in the catalogue (or a readable size) and the quote really is in the message.
    Anything else waits for a person to look at it.
    """
    safe = [
        row for row in store.read("Suggestions")
        if row["message_id"] == message_id and row["state"] == "pending" and row["type"] == "field_update"
        and row["confidence"] == "high" and row["catalogue_check"] == "ok" and row["quote_ok"] == "yes"
    ]
    approved = 0
    for row in safe:
        try:
            approve(store, row["suggestion_id"], reviewer)
        except (ChangedInSheet, RowNotFound, ValueError):
            # Changed in the Sheet, its item has gone, or the rules now refuse
            # the value (say the catalogue changed): left pending for a person.
            continue
        approved += 1
    return approved


def _approve_field_update(store: Store, suggestion: dict, reviewer: str, edited_value: str | None) -> None:
    """Write one item field, unless the Sheet changed since; then record it in SpecChanges."""
    field = suggestion["field"]
    raw = edited_value if edited_value is not None else suggestion["value"]
    value = _value_the_rules_allow(_catalogue(store), field, raw)
    key = {"order_id": suggestion["order_id"], "item_no": suggestion["item_no"]}
    # old_value is stored as text, the Sheet may hold the number 600: the store
    # compares them after tidying both, so "600" and 600 count as the same.
    _write_unless_changed(store, suggestion, "OrderItems", key, {field: value}, expect={field: suggestion["old_value"]})
    _record_change(store, suggestion, suggestion["item_no"], field, suggestion["old_value"], value, reviewer)


def _approve_new_item(store: Store, suggestion: dict, reviewer: str, edited_value: str | None) -> None:
    """Add the item to the order, then let its details be approved like any other change."""
    order_id = suggestion["order_id"]
    if not order_id:
        raise ValueError("Approve the new enquiry first: this item has no order yet")
    raw = edited_value if edited_value is not None else suggestion["value"]
    product = _value_the_rules_allow(_catalogue(store), "product", raw)
    items = [item for item in store.read("OrderItems") if item["order_id"] == order_id]
    item_no = _next_item_no(items)
    store.append("OrderItems", [{"order_id": order_id, "item_no": item_no, "product": product}])
    _record_change(store, suggestion, item_no, "product", "", product, reviewer)

    ref = _ref_of(suggestion["note"])
    for row in _pending_rows(store, suggestion["message_id"], "new_item_field"):
        if _ref_of(row["note"]) == ref:
            store.update("Suggestions", {"suggestion_id": row["suggestion_id"]},
                         {"type": "field_update", "item_no": item_no})


def _approve_new_enquiry(store: Store, suggestion: dict) -> None:
    """Create the customer and an Enquiry order, and move the message's item suggestions onto it."""
    message = _find(store, "Inbox", "message_id", suggestion["message_id"])
    # Two messages from one new person give two enquiries. Once the first is
    # approved, the second must not create the same customer again.
    existing = _customer_with_sender(message["sender"], store.read("Customers"))
    if existing:
        # The sender's email or phone stays out of the message: it is shown on screen.
        raise ValueError(f"This sender is already a customer. Reject this one; their first enquiry created "
                         f"{existing['customer_id']}: add these details to that order by hand")
    details = json.loads(suggestion["value"])

    customer_id = store.next_id("Customers", "customer_id", "C-", 4)
    customer = {"customer_id": customer_id, "name": details.get("name") or message["sender_name"]}
    for column in ("email", "phone", "instagram", "postcode"):
        customer[column] = details.get(column) or ""
    column = CHANNEL_COLUMN.get(message["channel"])
    if column and not customer.get(column):
        customer[column] = message["sender"]  # so their next message matches instantly
    store.append("Customers", [customer])

    order_id = store.next_id("Orders", "order_id", "HM-", 4)
    store.append("Orders", [{"order_id": order_id, "customer_id": customer_id,
                             "created": today().isoformat(), "status": "Enquiry"}])
    _update_message(store, message["message_id"], {"matched_order_id": order_id})
    for kind in ("new_item", "new_item_field"):
        for row in _pending_rows(store, message["message_id"], kind):
            store.update("Suggestions", {"suggestion_id": row["suggestion_id"]}, {"order_id": order_id})
    for draft in store.read("Drafts"):  # a reply drafted before the order existed
        if draft["message_id"] == message["message_id"] and not draft["order_id"]:
            store.update("Drafts", {"draft_id": draft["draft_id"]}, {"order_id": order_id})


def _approve_link_sender(store: Store, suggestion: dict) -> None:
    """Save the sender on the order's customer, in the column for the message's channel.

    Only into a blank cell: if someone filled it in meanwhile, their entry wins.
    """
    message = _find(store, "Inbox", "message_id", suggestion["message_id"])
    column = CHANNEL_COLUMN.get(message["channel"])
    if column is None:
        raise ValueError(f"Don't know where to save a contact from channel {message['channel']!r}")
    order = _find(store, "Orders", "order_id", suggestion["order_id"])
    _write_unless_changed(store, suggestion, "Customers", {"customer_id": order["customer_id"]},
                          {column: suggestion["value"]}, expect={column: ""})


def _approve_pick_order(store: Store, suggestion: dict, order_id: str | None) -> None:
    """The person says which order the message is about; now read it for that order.

    The reading happens before anything is saved: if Claude fails, the error
    goes up to the person and the pick stays pending so they can try again.
    """
    if order_id not in {order["order_id"] for order in store.read("Orders")}:
        raise ValueError(f"Choose an existing order to approve this (got {order_id!r})")
    message = _find(store, "Inbox", "message_id", suggestion["message_id"])
    changes = {"matched_order_id": order_id}
    # An earlier try may have saved the suggestions and then failed (say, saving
    # the draft). Reading again would save them twice, so only read once.
    already_read = any(row["type"] != "pick_order" for row in _saved_suggestions(store, message["message_id"]))
    if not already_read:
        changes["note"] = _inbox_note(message, _suggest_for_order(store, message, order_id))
    _update_message(store, message["message_id"], changes)


def _value_the_rules_allow(catalogue: Catalogue, field: str, raw: str):
    """The value the fixed rules accept for the Sheet, or ValueError with the reason.

    Every approved value is checked again here, edited or not, so only catalogue
    names and sensible sizes ever reach an order (the pricing rules rely on it).
    """
    check = check_value(catalogue, field, raw)
    if check.status != "ok":
        raise ValueError(f"Can't save {raw!r} as {field}: {check.note}")
    return check.value


def _write_unless_changed(store: Store, suggestion: dict, tab: str, key: dict, changes: dict, expect: dict) -> None:
    """Write, unless the cell changed in the Sheet since the suggestion was made.

    Why: people also type into the Sheet directly. Their edit wins: the
    suggestion stays pending with a note saying what the cell holds now.
    """
    try:
        store.update(tab, key, changes, expect=expect)
    except StaleWrite as stale:
        if _as_text(stale.actual) == _as_text(changes[stale.field]):
            # Someone already typed exactly this value: nothing to write and
            # nothing lost, so the approval goes ahead without a write.
            _set_note(store, suggestion, "Already in the Sheet: nothing to write")
            return
        now = _as_text(stale.actual) or "blank"
        _set_note(store, suggestion, f"Changed in the Sheet since this was suggested (now: {now})")
        raise ChangedInSheet(stale.field, stale.expected, stale.actual) from stale


def _record_change(store: Store, suggestion: dict, item_no: int, field: str, old_value, new_value, reviewer: str) -> None:
    """Add a SpecChanges row: who approved what, when, and the customer's words behind it."""
    store.append("SpecChanges", [{
        "change_id": store.next_id("SpecChanges", "change_id", "SC-", 5),
        "order_id": suggestion["order_id"], "item_no": item_no, "field": field,
        "old_value": _as_text(old_value), "new_value": _as_text(new_value),
        "source_message_id": suggestion["message_id"], "quote": suggestion["quote"],
        "approved_by": reviewer, "approved_at": _now(),
    }])


def _pending_suggestion(store: Store, suggestion_id: str) -> dict:
    """The suggestion, if it still awaits a decision. A decision is never made twice."""
    suggestion = _find(store, "Suggestions", "suggestion_id", suggestion_id)
    if suggestion["state"] != "pending":
        raise ValueError(f"Suggestion {suggestion_id} is already {suggestion['state']}")
    return suggestion


def _mark_reviewed(store: Store, suggestion_id: str, state: str, reviewer: str) -> None:
    store.update("Suggestions", {"suggestion_id": suggestion_id},
                 {"state": state, "reviewed_by": reviewer, "reviewed_at": _now()})


def _dependants(store: Store, suggestion: dict) -> list[dict]:
    """Pending suggestions that only make sense if this one is approved."""
    message_id = suggestion["message_id"]
    if suggestion["type"] == "new_enquiry":
        return _pending_rows(store, message_id, "new_item") + _pending_rows(store, message_id, "new_item_field")
    if suggestion["type"] == "new_item":
        ref = _ref_of(suggestion["note"])
        return [row for row in _pending_rows(store, message_id, "new_item_field") if _ref_of(row["note"]) == ref]
    return []


def _set_note(store: Store, suggestion: dict, note: str) -> None:
    store.update("Suggestions", {"suggestion_id": suggestion["suggestion_id"]}, {"note": note})


def _saved_suggestions(store: Store, message_id: str) -> list[dict]:
    return [row for row in store.read("Suggestions") if row["message_id"] == message_id]


def _pending_rows(store: Store, message_id: str, kind: str) -> list[dict]:
    return [row for row in store.read("Suggestions")
            if row["message_id"] == message_id and row["type"] == kind and row["state"] == "pending"]


# --- Order status ------------------------------------------------------------------------

def suggest_next_status(order: dict, items: list[dict]) -> str | None:
    """The status the spec points to, or None. Only a suggestion: a person sets it."""
    if not items or order.get("status") not in SPEC_STATUSES:
        return None
    if all(not missing_fields(item) for item in items):
        return "Quoted"  # every required detail is in the Sheet, so the rules can price it
    if order["status"] != "Awaiting customer":
        return "Awaiting customer"
    return None


def set_status(store: Store, order_id: str, status: str) -> None:
    """Change an order's status (a person's decision), refusing anything not on the list."""
    if status not in STATUSES:
        raise ValueError(f"Unknown status {status!r}")
    store.update("Orders", {"order_id": order_id}, {"status": status})


# --- Small helpers -------------------------------------------------------------------------

def _find(store: Store, tab: str, column: str, value: str) -> dict:
    for row in store.read(tab):
        if row[column] == value:
            return row
    raise RowNotFound(f"{tab}: no row with {column} {value}")


def _find_or_blank(store: Store, tab: str, column: str, value: str) -> dict:
    try:
        return _find(store, tab, column, value)
    except RowNotFound:
        return {}


def _update_message(store: Store, message_id: str, changes: dict) -> None:
    store.update("Inbox", {"message_id": message_id}, changes)


def _catalogue(store: Store) -> Catalogue:
    return Catalogue.from_rows(store.read("Catalogue"))


def _recent_messages(store: Store, message: dict, order_id: str) -> list[dict]:
    """The last few earlier messages on this order, oldest first, as background for Claude."""
    earlier = [
        other for other in store.read("Inbox")
        if other["matched_order_id"] == order_id and other["message_id"] != message["message_id"]
        and other["received_at"] <= message["received_at"]
    ]
    earlier.sort(key=lambda other: (other["received_at"], other["message_id"]))
    return earlier[-RECENT_MESSAGES:]


def _item_with_number(items: list[dict], item_no: int | None) -> dict | None:
    for item in items:
        if item["item_no"] == item_no:
            return item
    return None


def _next_item_no(items: list[dict]) -> int:
    """One more than the highest item number on the order (1 for an order with no items)."""
    numbers = [item["item_no"] for item in items if isinstance(item["item_no"], int)]
    return max(numbers, default=0) + 1


def _as_text(value) -> str:
    """A Sheet value as text for comparing and saving: blank is "", 600 is "600"."""
    return "" if value is None else str(value)


def _now() -> str:
    """Date and time to the minute, the Sheet's date-time format (YYYY-MM-DD HH:MM)."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")
