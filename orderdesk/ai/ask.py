"""Answer a question from the office about one order, citing the messages used."""

from orderdesk.ai.client import call_structured
from orderdesk.ai.prompts import ASK_SYSTEM, escape_text, render_messages, render_order
from orderdesk.ai.schemas import AskAnswer


def ask_order(question: str, order: dict, items: list[dict], messages: list[dict],
              changes: list[dict]) -> AskAnswer:
    """Ask Claude, then keep only citations that point at messages we actually sent it."""
    prompt = "\n\n".join([
        "The question: " + escape_text(question),
        render_order(order, items),
        "Approved spec changes, oldest first:\n" + _render_changes(changes),
        "The order's messages:\n" + (render_messages(messages) or "(no messages)"),
    ])
    answer = call_structured(ASK_SYSTEM, prompt, AskAnswer, effort="medium")
    return AskAnswer(answer=answer.answer, message_ids=_real_ids(answer.message_ids, messages),
                     found_in_data=answer.found_in_data)


def _real_ids(cited: list[str], messages: list[dict]) -> list[str]:
    """Drop invented or repeated message IDs, keeping the order Claude gave them in."""
    known = {message["message_id"] for message in messages}
    kept: list[str] = []
    for message_id in cited:
        if message_id in known and message_id not in kept:
            kept.append(message_id)
    return kept


def _render_changes(changes: list[dict]) -> str:
    """One line per change, inside a <changes> tag. The quote is customer text, so it is escaped."""
    if not changes:
        return "(none)"
    lines = [
        escape_text(
            f"{change.get('change_id')}: item {change.get('item_no')} {change.get('field')} "
            f"changed from {change.get('old_value') or '(blank)'} to {change.get('new_value')}, "
            f"from message {change.get('source_message_id')} (\"{change.get('quote')}\"), "
            f"approved {change.get('approved_at')}"
        )
        for change in changes
    ]
    return "<changes>\n" + "\n".join(lines) + "\n</changes>"
