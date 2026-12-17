"""Small helpers every Order Desk page uses: the Sheet, the reviewer, and how things look."""

import html
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

# `streamlit run app/Today.py` only puts app/ on the import path; add the project folder so `import orderdesk` works.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from orderdesk.config import load_settings  # noqa: E402
from orderdesk.rules.catalogue import Catalogue  # noqa: E402
from orderdesk.store import Store, get_store  # noqa: E402

APP_DIR = Path(__file__).resolve().parent
ORDERS_PAGE = "pages/2_Orders.py"  # paths are relative to Today.py, the app's entry point

STAFF = ["Sam", "Priya", "Tom", "Ellie", "Marcus"]
DEFAULT_REVIEWER = "Priya"

# Order statuses grouped by stage, so the badge colour says roughly where an order is.
STATUS_COLOURS = {
    "Enquiry": "blue", "Spec in progress": "blue",
    "Awaiting customer": "orange", "Quoted": "orange", "Invoiced": "orange",
    "Deposit paid": "violet", "In production": "violet", "Ready for delivery": "violet", "Delivery booked": "violet",
    "Delivered": "green", "Paid": "green",
}

# The three checks on each AI suggestion, as (colour, words). Green is safe, orange
# needs a look, red is doubtful. The words matter as much as the colour.
CONFIDENCE_CHIPS = {"high": ("green", "Claude is sure"), "medium": ("orange", "Claude is fairly sure"),
                    "low": ("red", "Claude is unsure")}
CATALOGUE_CHIPS = {"ok": ("green", "Passes the catalogue check"), "out_of_range": ("orange", "Size looks wrong"),
                   "unreadable": ("orange", "Couldn't read the size"), "not_in_catalogue": ("red", "Not in the catalogue")}
QUOTE_CHIPS = {"yes": ("green", "Customer's words found"), "no": ("red", "Customer's words not found")}
UNCHECKED = ("gray", "Not checked")

# The inbox pipeline marks urgent messages with a note like "URGENT: <reason>",
# and joins several notes with " | ".
URGENT_PREFIX = "URGENT: "
NOTE_SEPARATOR = " | "
URGENT_DAYS = 7  # urgent messages stay on Today for a week

MARKDOWN_SPECIALS = set("\\`*_{}[]()<>#+-.!|$~:")


# --- Page set-up ---------------------------------------------------------------------------

def page_setup(title: str) -> str:
    """Set the browser tab title and draw the sidebar. Returns who is reviewing."""
    st.set_page_config(page_title=title, layout="wide")
    name = reviewer()
    refresh_button()
    return name


def store() -> Store:
    """The Sheet (or the local workbook), opened once per browser session.

    Why session_state: opening the Google Sheet takes a few seconds, so each
    person's session opens it once and keeps it. Tests put their own store here.
    """
    if "store" not in st.session_state:
        try:
            opened = get_store(load_settings())
            opened.ensure_tabs()  # a brand-new Sheet gets its tabs, so pages show empty states
        except Exception as error:  # e.g. no service-account file, or the Sheet isn't shared with it
            st.error(f"Couldn't open the Sheet: {error}")
            st.stop()
        st.session_state["store"] = opened
    return st.session_state["store"]


def reviewer() -> str:
    """Who is approving, chosen in the sidebar. Their name goes on every approval.

    Streamlit forgets a widget's value when you move to another page, so the
    choice is kept under "reviewer" and copied into the widget on every page
    (the way Streamlit's documentation suggests).
    """
    if "reviewer" not in st.session_state:
        st.session_state["reviewer"] = DEFAULT_REVIEWER
    st.session_state["reviewer_widget"] = st.session_state["reviewer"]
    st.sidebar.selectbox("Who is reviewing?", STAFF, key="reviewer_widget", on_change=_keep_reviewer)
    return st.session_state["reviewer"]


def _keep_reviewer() -> None:
    st.session_state["reviewer"] = st.session_state["reviewer_widget"]


def refresh_button() -> None:
    """Re-read the Sheet, e.g. after someone has typed into it directly."""
    if st.sidebar.button("Refresh from the Sheet"):
        store().refresh()  # the Google Sheet store caches what it read; this drops the cache
        st.rerun()


def catalogue() -> Catalogue:
    return Catalogue.from_rows(store().read("Catalogue"))


# --- Showing things ------------------------------------------------------------------------

def greeting(name: str, hour: int) -> str:
    """'Good morning, Priya' before noon, afternoon until 6pm, then evening."""
    if hour < 12:
        part = "morning"
    elif hour < 18:
        part = "afternoon"
    else:
        part = "evening"
    return f"Good {part}, {name}"


def money(amount) -> str:
    """Pounds with thousands commas and pence: 1234.5 -> '£1,234.50'. Blank is £0.00."""
    try:
        value = Decimal(str(amount or 0))  # via str so 0.1 stays exactly 0.1
    except InvalidOperation:
        return str(amount)  # hand-typed text in a money cell: show it as it is
    sign = "-" if value < 0 else ""
    return f"{sign}£{abs(value):,.2f}"


def status_badge(status: str) -> str:
    """The status as a coloured Markdown badge, for st.markdown."""
    colour = STATUS_COLOURS.get(status, "gray")
    return f":{colour}-badge[{status or 'No status'}]"


def order_link(order_id: str) -> None:
    """A link to the order on the Orders page (as ?order=HM-1042).

    The Orders page is built in a later step; until it exists, show the plain ID.
    """
    if (APP_DIR / ORDERS_PAGE).exists():
        st.page_link(ORDERS_PAGE, label=order_id, query_params={"order": order_id})
    else:
        st.markdown(f"**{order_id}**")


def plain(text) -> str:
    """Customer (or Sheet) text made safe to show through Markdown: every special character is escaped.

    Why: st.markdown, captions and expander labels all apply Markdown, so a
    sender called "**Sale** [click](http://...)" would otherwise turn into bold
    text and a link. With a backslash in front, each character shows as itself.
    """
    return "".join("\\" + character if character in MARKDOWN_SPECIALS else character for character in str(text or ""))


def urgent_reason(note: str) -> str | None:
    """The reason from an Inbox note like "URGENT: leak | draft failed", or None if not urgent."""
    if not note.startswith(URGENT_PREFIX):
        return None
    return note.removeprefix(URGENT_PREFIX).split(NOTE_SEPARATOR)[0]


def parse_date(text) -> date | None:
    """The date at the start of a Sheet cell ("2026-12-10" or "2026-12-10 09:00"), or None."""
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None  # blank or hand-typed: treated as unknown


def recent_urgent(inbox: list[dict], now: date) -> list[dict]:
    """Urgent messages from the last week, newest first.

    Every urgent message shows, whether or not it has anything to approve:
    a complaint or a deadline often changes no field at all.
    """
    urgent = [row for row in inbox if urgent_reason(row["note"]) is not None and _within_a_week(row, now)]
    return sorted(urgent, key=lambda row: (row["received_at"], row["message_id"]), reverse=True)


def _within_a_week(message: dict, now: date) -> bool:
    day = parse_date(message["received_at"])
    return day is not None and 0 <= (now - day).days <= URGENT_DAYS


def check_chips(suggestion: dict) -> list[tuple[str, str]]:
    """The suggestion's three checks (confidence, catalogue, quote) as (colour, words)."""
    return [
        CONFIDENCE_CHIPS.get(suggestion.get("confidence"), UNCHECKED),
        CATALOGUE_CHIPS.get(suggestion.get("catalogue_check"), UNCHECKED),
        QUOTE_CHIPS.get(suggestion.get("quote_ok"), UNCHECKED),
    ]


def highlight_quotes(body: str, quotes: list[str]) -> str:
    """The message as safe HTML, with each quote the AI relied on wrapped in <mark>.

    Quotes are found in the customer's raw text, then every piece is escaped
    on its own, so a message containing <script> shows as text and never runs,
    and a highlight can never cut an escaped "&amp;" in half. Overlapping quotes
    are merged into one highlight, so the tags never cross. Show the result
    with st.html (not st.markdown), so no Markdown is applied to it either.
    """
    text = body or ""
    spans = []
    for quote in quotes:
        if quote:
            for found in re.finditer(re.escape(quote), text, flags=re.IGNORECASE):
                spans.append((found.start(), found.end()))

    pieces, position = [], 0
    for start, end in _merge(sorted(spans)):
        pieces += [html.escape(text[position:start]), "<mark>", html.escape(text[start:end]), "</mark>"]
        position = end
    pieces.append(html.escape(text[position:]))
    return "".join(pieces).replace("\n", "<br>")  # HTML ignores newlines, so keep the customer's line breaks


def _merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Join (start, end) ranges that touch or overlap. Expects them sorted by start."""
    merged: list[tuple[int, int]] = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def flash(kind: str, text: str) -> None:
    """Keep a message to show after the next rerun (e.g. 'Approved 3 changes'). kind: success or warning."""
    st.session_state["flash"] = (kind, text)


def show_flash() -> None:
    """Show, once, the message kept by flash(). A toast, so it is seen wherever the page is scrolled to."""
    if "flash" in st.session_state:
        kind, text = st.session_state.pop("flash")
        st.toast(text, icon=":material/check_circle:" if kind == "success" else ":material/warning:")
