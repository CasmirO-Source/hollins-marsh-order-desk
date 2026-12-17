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
from orderdesk.rules.spec import field_states, missing_fields  # noqa: E402
from orderdesk.store import Store, get_store  # noqa: E402

APP_DIR = Path(__file__).resolve().parent
ORDERS_PAGE = "pages/2_Orders.py"  # paths are relative to Today.py, the app's entry point
WORDMARK = APP_DIR / "assets" / "wordmark.svg"  # "Hollins & Marsh, Order Desk", at the top of the sidebar

STAFF = ["Sam", "Priya", "Tom", "Ellie", "Marcus"]
DEFAULT_REVIEWER = "Priya"

# The badge colours come from the theme in .streamlit/config.toml: "blue" is Egyptian Blue,
# "gray" is Stone Blue, "orange" is amber and "red" is a deep maroon.

# Order statuses grouped by who has the next move, so the badge colour says roughly where an order is.
STATUS_COLOURS = {
    # With us: the spec, the workshop and the vans.
    "Enquiry": "blue", "Spec in progress": "blue",
    "Deposit paid": "blue", "In production": "blue", "Ready for delivery": "blue", "Delivery booked": "blue",
    # Waiting on the customer: a reply, a deposit or a payment.
    "Awaiting customer": "orange", "Quoted": "orange", "Invoiced": "orange",
    # Finished.
    "Delivered": "gray", "Paid": "gray",
}

# The three checks on each AI suggestion, as (colour, words). Blue is safe, orange
# needs a look, red is doubtful. The words matter as much as the colour.
CONFIDENCE_CHIPS = {"high": ("blue", "Claude is sure"), "medium": ("orange", "Claude is fairly sure"),
                    "low": ("red", "Claude is unsure")}
CATALOGUE_CHIPS = {"ok": ("blue", "Passes the catalogue check"), "out_of_range": ("orange", "Size looks wrong"),
                   "unreadable": ("orange", "Couldn't read the size"), "not_in_catalogue": ("red", "Not in the catalogue")}
QUOTE_CHIPS = {"yes": ("blue", "Customer's words found"), "no": ("red", "Customer's words not found")}
UNCHECKED = ("gray", "Not checked")
# An icon on each chip, so the meaning doesn't rest on colour alone.
CHIP_ICONS = {"blue": ":material/check:", "orange": ":material/error:", "red": ":material/close:",
              "gray": ":material/remove:"}

# The theme (.streamlit/config.toml) sets every colour and font it can. It has one accent colour
# (Egyptian Blue) and no setting for heading or page-link colours, so these few fixed rules add:
# scarlet primary buttons (the only scarlet in the app: "click here"), and blue headings and order links.
# Fixed text only: no customer or Sheet text ever goes into this string.
BRAND_CSS = """<style>
button[kind="primary"]:not(:disabled) { background-color: #D21F3C; border-color: #D21F3C; color: #FFFFFF; }
button[kind="primary"]:not(:disabled):hover { background-color: #B0172F; border-color: #B0172F; }
.stHeading h1, .stHeading h2, .stHeading h3 { color: #1034A6; }
.stPageLink a span { color: #1034A6; }
</style>"""

# The inbox pipeline marks urgent messages with a note like "URGENT: <reason>",
# and joins several notes with " | ".
URGENT_PREFIX = "URGENT: "
NOTE_SEPARATOR = " | "
URGENT_DAYS = 7  # urgent messages stay on Today for a week

MARKDOWN_SPECIALS = set("\\`*_{}[]()<>#+-.!|$~:")


# --- Page set-up ---------------------------------------------------------------------------

def page_setup(title: str, icon: str) -> str:
    """Set the browser tab's title and icon, add the brand, and draw the sidebar. Returns who is reviewing."""
    st.set_page_config(page_title=title, page_icon=icon, layout="wide")
    st.logo(str(WORDMARK), size=48)
    st.html(BRAND_CSS)  # only <style>, so it takes no room on the page
    name = reviewer()
    refresh_button()
    return name


def page_header(title: str, subtitle: str) -> None:
    """The same header on every page: the title, and one line saying what the page is for."""
    st.title(title)
    st.caption(subtitle)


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
    if st.sidebar.button("Refresh from the Sheet", icon=":material/refresh:"):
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
    """The status as a coloured Markdown badge, for st.markdown.

    The status may be hand-typed in the Sheet, so it goes through plain(): a "]" would end the badge early.
    """
    colour = STATUS_COLOURS.get(status, "gray")
    return f":{colour}-badge[{plain(status) or 'No status'}]"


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


def chips_markdown(suggestion: dict) -> str:
    """The three checks as a row of Markdown badges, each with an icon. The words are fixed text, never Sheet text."""
    return " ".join(f":{colour}-badge[{CHIP_ICONS[colour]} {text}]" for colour, text in check_chips(suggestion))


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


# --- The Orders page ---------------------------------------------------------------------------
# Plain functions of the Sheet's rows, kept here so the Orders page stays short.

CHANGED_IN_SHEET = "This order changed in the Sheet since you opened it. Reload and try again."
FIELD_LABELS = {"product": "Product", "width_mm": "Width", "depth_mm": "Depth", "height_mm": "Height",
                "paint_colour": "Paint colour", "stone_top": "Stone top", "basin": "Basin", "taps": "Taps",
                "waste": "Waste", "handles": "Handles"}
CHANNEL_NAMES = {"email": "Email", "whatsapp": "WhatsApp", "instagram": "Instagram", "phone_note": "Phone note"}
STATE_MARKERS = {"confirmed": "✓", "pending": "⏳", "missing": "✗"}


def _squash(text) -> str:
    """Lower case with every space removed, so a search for 'sw182pt' finds 'SW18 2PT'."""
    return "".join(str(text or "").lower().split())


def find_orders(orders: list[dict], customers: dict[str, dict], search: str, status: str | None) -> list[dict]:
    """Orders whose number, postcode or customer details contain the search, newest first.

    Looks at the order number, delivery postcode, and the customer's name, postcode,
    email, phone, WhatsApp and Instagram. Case and spaces are ignored. status None means any.
    An order number typed twice in the Sheet is listed once (the first row).
    """
    wanted = _squash(search)
    found, seen = [], set()
    for order in orders:
        customer = customers.get(order["customer_id"], {})
        fields = [order["order_id"], order["delivery_postcode"]] + [
            customer.get(column) for column in ("name", "postcode", "email", "phone", "whatsapp", "instagram")]
        matches = (status is None or order["status"] == status) and any(wanted in _squash(f) for f in fields)
        if matches and order["order_id"] not in seen:
            found.append(order)
            seen.add(order["order_id"])
    return sorted(found, key=lambda order: (order["created"], order["order_id"]), reverse=True)


def channel_name(channel: str) -> str:
    """'whatsapp' -> 'WhatsApp'. Anything unexpected is just 'Message'."""
    return CHANNEL_NAMES.get(channel, "Message")


def words_for(fields: list[str]) -> str:
    """Field names in plain words: ['paint_colour', 'taps'] -> 'paint colour, taps'."""
    return ", ".join(FIELD_LABELS.get(field, field).lower() for field in fields)


def _waiting_for(item: dict, pending: list[dict]) -> list[dict]:
    """The pending field changes for this item (they are waiting for a person in the Inbox)."""
    return [row for row in pending if row["type"] == "field_update" and row["item_no"] == item["item_no"]]


def item_lines(item: dict, pending: list[dict]) -> list[str]:
    """One line per field, marked ✓ confirmed, ⏳ waiting for approval or ✗ missing."""
    waiting = _waiting_for(item, pending)
    lines = []
    for field, state in field_states(item, waiting).items():
        if state == "pending":
            shown = ", ".join(row["value"] for row in waiting if row["field"] == field) + ", waiting for approval"
        elif state == "missing":
            shown = "missing"
        elif item[field] is None or str(item[field]).strip() == "":
            shown = "standard" if field == "handles" else "not needed"  # blank, and this product doesn't need it
        else:
            shown = f"{item[field]} mm" if field.endswith("_mm") else str(item[field])
        lines.append(f"{STATE_MARKERS[state]} {FIELD_LABELS[field]}: {shown}")
    return lines


def still_needed(items: list[dict], pending: list[dict]) -> dict[int, list[str]]:
    """{item number: fields} the customer must still tell us.

    Fields waiting for approval are left out: the customer has already told us
    those, so a chase must not ask again. Only answers that passed the catalogue
    check count, though: a colour we don't make still needs a usable answer.
    """
    needed = {}
    for item in items:
        usable = [row for row in _waiting_for(item, pending) if row["catalogue_check"] == "ok"]
        states = field_states(item, usable)
        missing = [field for field, state in states.items() if state == "missing"]
        if missing:
            needed[item["item_no"]] = missing
    return needed


def missing_words(missing: dict) -> str:
    """{1: ['paint_colour'], 2: ['width_mm']} -> 'item 1 needs paint colour; item 2 needs width'."""
    return "; ".join(f"item {item_no} needs {words_for(fields)}" for item_no, fields in missing.items())


def why_not_priceable(items: list[dict]) -> str:
    """Why the rules can't price the order yet, in plain words, or "" when they can try.

    Uses the Sheet as it is: a detail waiting for approval isn't in the Sheet yet.
    """
    if not items:
        return "Add an item first: there is nothing to price."
    missing = {item["item_no"]: missing_fields(item) for item in items if missing_fields(item)}
    return f"Can't price yet: {missing_words(missing)}." if missing else ""


def latest_draft(drafts: list[dict]) -> dict | None:
    """The newest Drafts row, whatever its state, or None. Older drafts were replaced by it."""
    return max(drafts, key=lambda row: (row["created_at"], row["draft_id"]), default=None)


def chase_channel(messages: list[dict]) -> str:
    """Reply on the channel the customer last used (messages oldest first); email if they haven't written."""
    return (messages[-1]["channel"] if messages else "") or "email"


def timeline(messages: list[dict], changes: list[dict]) -> list[tuple[str, str]]:
    """Messages and approved changes merged, newest first, as (heading, text) pairs.

    The heading holds only times, IDs and names the app wrote; the text holds
    customer words and is shown with st.text. At the same minute, an approval is
    listed above the message it came from (it happened after it).
    """
    entries = []
    for message in messages:
        heading = f"{message['received_at']} · {channel_name(message['channel'])} · {message['message_id']}"
        sender = message["sender_name"] or message["sender"]
        first_line = f"{sender} · {message['subject']}" if message["subject"] else sender
        text = f"{first_line}\n{message['body']}"
        entries.append((message["received_at"], 0, heading, text))
    for change in changes:
        heading = f"{change['approved_at']} · Approved by {change['approved_by']}"
        field = FIELD_LABELS.get(change["field"], change["field"]).lower()
        text = f"Item {change['item_no']} {field}: {change['old_value'] or 'blank'} → {change['new_value']}"
        if change["quote"]:
            text += f"\nCustomer wrote: \"{change['quote']}\""
        entries.append((change["approved_at"], 1, heading, text))
    entries.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)  # by time, then approvals first
    return [(heading, text) for _time, _order, heading, text in entries]


def problem(where: str, text: str) -> None:
    """Keep a problem to show next to the button that caused it.

    A button's on_click callback runs before the page is drawn, so it can't put
    a warning in the right place itself: it leaves it here, and the panel that
    holds the button shows it with show_problem(where).
    """
    st.session_state[f"problem_{where}"] = text


def show_problem(where: str) -> None:
    """Show, once, the problem a callback left for this panel."""
    text = st.session_state.pop(f"problem_{where}", None)
    if text:
        st.warning(text)
