"""Which order is a new message about?

Fixed rules go first: if the sender is a known customer with exactly one open
order, that is the answer and Claude is never asked (free, instant, certain).
Only the harder cases go to Claude, and Claude may only pick from a short list
of candidate orders that we chose. Anything outside that list is refused.
"""

import re

from orderdesk.ai.client import call_structured
from orderdesk.ai.prompts import MATCH_SYSTEM, escape_text, render_messages
from orderdesk.ai.schemas import MatchResult
from orderdesk.schema import CLOSED_STATUSES

CONTACT_COLUMNS = ["email", "phone", "whatsapp", "instagram"]
RECENT_CANDIDATES = 15  # how many of the newest open orders an unknown sender is compared with

# The order details Claude sees for each candidate: enough to recognise it, nothing more.
CANDIDATE_FIELDS = ["order_id", "customer_id", "project_name", "status", "created", "delivery_postcode", "notes"]


def normalise_sender(sender: str) -> str:
    """Put an email, phone number or Instagram handle into one standard form.

    Why: the same person can be written "+44 7700 900123" in WhatsApp and
    "07700900123" in the Sheet. Comparing standard forms makes those equal.
    """
    text = str(sender or "").strip()
    if "@" in text and not text.startswith("@"):
        return text.lower()  # an email address
    if text and re.fullmatch(r"[\d\s+()\-.]+", text):
        return _normalise_phone(text)
    return text.lstrip("@").lower()  # an Instagram handle


def _normalise_phone(text: str) -> str:
    """Digits only, with the UK country code 44 turned back into a leading 0."""
    digits = re.sub(r"\D", "", text)
    if digits.startswith("00"):
        digits = digits[2:]  # "0044 7700...": 00 is how "+" is dialled from abroad
    if digits.startswith("44"):
        digits = "0" + digits[2:]
    if digits.startswith("00"):
        digits = digits[1:]  # "+44 (0)7700..." leaves a doubled 0
    if len(digits) == 10 and digits.startswith("7"):
        digits = "0" + digits  # "7700900123": a mobile typed without its leading 0
    return digits


def match_message(message: dict, customers: list[dict], orders: list[dict]) -> MatchResult:
    """Decide which order (if any) a message belongs to."""
    known = _customers_with_sender(message.get("sender", ""), customers)
    open_orders = [order for order in orders if order.get("status") not in CLOSED_STATUSES]

    if known:
        known_ids = {customer["customer_id"] for customer in known}
        candidates = [order for order in open_orders if order.get("customer_id") in known_ids]
        if len(known) == 1 and len(candidates) == 1:
            return MatchResult(decision="existing_order", order_id=candidates[0]["order_id"],
                               customer_id=known[0]["customer_id"], confidence="high",
                               reason="Known sender with one open order")
    else:
        candidates = _candidates_for_unknown_sender(message, customers, open_orders)

    prompt = _build_prompt(message, known, candidates, customers)
    answer = call_structured(MATCH_SYSTEM, prompt, MatchResult, effort="low")
    return _check_answer(answer, known, candidates)


def _customers_with_sender(sender: str, customers: list[dict]) -> list[dict]:
    """Customers with any contact detail equal to the sender. A blank never matches."""
    wanted = normalise_sender(sender)
    if not wanted:
        return []
    return [
        customer for customer in customers
        if any(normalise_sender(customer.get(column, "")) == wanted for column in CONTACT_COLUMNS)
    ]


def _candidates_for_unknown_sender(message: dict, customers: list[dict], open_orders: list[dict]) -> list[dict]:
    """The newest open orders, plus any open order whose customer's surname is in the message.

    Why both: most messages are about recent work, but an older customer writing
    from a new number usually signs their name.
    """
    # Newest first by created date; on the same day the higher order id is newer.
    newest = sorted(open_orders, key=lambda order: (str(order.get("created") or ""), order["order_id"]), reverse=True)
    candidates = newest[:RECENT_CANDIDATES]

    named_ids = _customers_named_in(str(message.get("body") or ""), customers)
    for order in newest[RECENT_CANDIDATES:]:
        if order.get("customer_id") in named_ids:
            candidates.append(order)
    return candidates


def _customers_named_in(body: str, customers: list[dict]) -> set[str]:
    """IDs of customers whose last name appears in the text as a whole word, any case."""
    found = set()
    for customer in customers:
        words = str(customer.get("name", "")).split()
        if words and re.search(rf"\b{re.escape(words[-1])}\b", body, re.IGNORECASE):
            found.add(customer["customer_id"])
    return found


def _build_prompt(message: dict, known: list[dict], candidates: list[dict], customers: list[dict]) -> str:
    """The per-message part of the request. The system prompt stays fixed so it caches."""
    if known:
        sender_line = "The sender is a known customer: " + ", ".join(
            f"{customer['customer_id']} ({escape_text(customer.get('name', ''))})" for customer in known
        )
    else:
        sender_line = "The sender is not in our customer list."

    names = {customer["customer_id"]: customer.get("name", "") for customer in customers}
    if candidates:
        orders_text = "\n\n".join(_render_candidate(order, names) for order in candidates)
    else:
        orders_text = "(no open orders to choose from)"

    return "\n\n".join([
        sender_line,
        f"Sender: {escape_text(message.get('sender', ''))}\n"
        f"Sender name: {escape_text(message.get('sender_name', ''))}\n"
        f"Subject: {escape_text(message.get('subject', ''))}",
        "The message:\n" + render_messages([message]),
        "Candidate orders (only these order IDs may be used):\n" + orders_text,
    ])


def _render_candidate(order: dict, names: dict[str, str]) -> str:
    """One candidate order in an <order> tag, with Sheet text escaped."""
    lines = [f"{field}: {escape_text(order.get(field, ''))}" for field in CANDIDATE_FIELDS]
    lines.insert(2, f"customer_name: {escape_text(names.get(order.get('customer_id'), ''))}")
    return "<order>\n" + "\n".join(lines) + "\n</order>"


def _check_answer(answer: MatchResult, known: list[dict], candidates: list[dict]) -> MatchResult:
    """Fixed rules applied to Claude's answer: it may only use the IDs we gave it."""
    candidate_customer = {order["order_id"]: order.get("customer_id") for order in candidates}
    decision, order_id, confidence, reason = answer.decision, answer.order_id, answer.confidence, answer.reason

    if decision == "existing_order" and order_id not in candidate_customer:
        reason = f"Claude picked an order that is not one of the candidates ({order_id or 'none given'}). {reason}"
        decision, confidence = "unsure", "low"
    elif decision == "existing_order" and confidence == "low":
        # A low-confidence match is only a guess, so a person picks the order (spec 6.5.1).
        reason = f"Claude thinks it may be {order_id}, but isn't sure. {reason}"
        decision = "unsure"
    if decision != "existing_order":
        order_id = None  # only a confirmed match carries an order

    if len(known) == 1:
        customer_id = known[0]["customer_id"]  # we know who sent it; don't take Claude's word
    elif order_id is not None and answer.customer_id == candidate_customer[order_id]:
        customer_id = answer.customer_id
    else:
        customer_id = None

    return MatchResult(decision=decision, order_id=order_id, customer_id=customer_id,
                       confidence=confidence, reason=reason)
