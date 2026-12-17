"""Draft a friendly message chasing the details an order still needs.

Claude writes the words; a person reads and edits every draft before it is sent.
"""

from orderdesk.ai.client import AIError, call_structured
from orderdesk.ai.prompts import DRAFT_SYSTEM, escape_text, render_messages, render_order
from orderdesk.ai.schemas import DraftResult
from orderdesk.rules.catalogue import Catalogue
from orderdesk.schema import FIELD_CATEGORY

EMAIL_SIGN_OFF = "Best wishes, The Hollins & Marsh team"
SHORT_MESSAGE_WORDS = 80


def draft_chase(order: dict, customer: dict, items: list[dict], missing: dict[int, list[str]],
                questions: list[str], channel: str, recent: list[dict], catalogue: Catalogue,
                reply_to: str = "") -> str:
    """Return the draft text. Raises AIError if Claude sends back nothing.

    `reply_to` is the name of whoever wrote the latest message. A partner or
    builder sometimes writes about the customer's order, and the reply should
    answer them, not greet the customer.
    """
    parts = [
        f"Write a message to {escape_text(customer.get('name', ''))} on {escape_text(channel)}.",
        _channel_instructions(channel),
        render_order(order, items),
        "Still needed from the customer:\n" + _render_missing(missing),
    ]
    options = _options_for_missing(missing, catalogue)
    if options:
        parts.append("Catalogue options for the missing choices (offer only these):\n" + options)
    if questions:
        parts.append("Questions the customer asked:\n" + "\n".join(f"- {escape_text(q)}" for q in questions))
    if recent:
        parts.append("Recent messages:\n" + render_messages(recent))
    if reply_to.strip() and not _same_name(reply_to, customer.get("name", "")):
        parts.append(f"The latest message is from {escape_text(reply_to)}, not the customer: reply to them.")

    result = call_structured(DRAFT_SYSTEM, "\n\n".join(parts), DraftResult, effort="low")
    body = result.body.strip()
    if not body:
        raise AIError("Claude returned an empty draft")
    return body


def _same_name(first: str, second: str) -> bool:
    """Names compared ignoring case and extra spaces: " jo  FLETCHER" is "Jo Fletcher"."""
    return " ".join(str(first or "").lower().split()) == " ".join(str(second or "").lower().split())


def _channel_instructions(channel: str) -> str:
    """Email is a little fuller; every other channel is a short chat message."""
    if channel == "email":
        return ("Start with a greeting using the customer's first name, and end with this sign-off: "
                f"{EMAIL_SIGN_OFF}")
    return f"Keep it under {SHORT_MESSAGE_WORDS} words, like a friendly chat message."


def _render_missing(missing: dict[int, list[str]]) -> str:
    lines = [f"- Item {item_no}: {', '.join(fields)}" for item_no, fields in sorted(missing.items()) if fields]
    return "\n".join(lines) or "(nothing)"


def _options_for_missing(missing: dict[int, list[str]], catalogue: Catalogue) -> str:
    """Catalogue names only for the categories still missing, so the draft stays short.

    Measurements have no options: the customer just tells us the size.
    """
    missing_fields = {field for fields in missing.values() for field in fields}
    lines = []
    for field, category in FIELD_CATEGORY.items():
        if field in missing_fields:
            names = sorted(catalogue.options(category))
            if names:
                lines.append(f"{category.capitalize()} options: " + "; ".join(names))
    return "\n".join(lines)
