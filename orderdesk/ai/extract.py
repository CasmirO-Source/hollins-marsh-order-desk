"""Read one customer message and list what it changes on the order.

Claude only reports. Every finding becomes a suggestion that fixed rules check
(catalogue, measurements, exact quote) and a person approves before anything
is written to the Sheet.
"""

from orderdesk.ai.client import call_structured
from orderdesk.ai.prompts import EXTRACT_SYSTEM, render_catalogue, render_messages, render_order
from orderdesk.ai.schemas import ExtractResult
from orderdesk.rules.catalogue import Catalogue


def extract_spec(message: dict, order: dict | None, items: list[dict], recent: list[dict],
                 catalogue: Catalogue) -> ExtractResult:
    """Ask Claude what the message decides. `order` is None for a new enquiry."""
    if order is None:
        order_text = "This is a new enquiry: there is no order yet."
    else:
        order_text = "The order as it stands:\n" + render_order(order, items)

    parts = ["The catalogue:\n" + render_catalogue(catalogue), order_text]
    if recent:
        # Earlier messages help Claude spot a change of mind, but every quote
        # must come from the new message, so they are labelled as background.
        parts.append("Earlier messages, for background only (do not report findings from these):\n"
                     + render_messages(recent))
    parts.append("The new message to read:\n" + render_messages([message]))

    return call_structured(EXTRACT_SYSTEM, "\n\n".join(parts), ExtractResult, effort="medium")
