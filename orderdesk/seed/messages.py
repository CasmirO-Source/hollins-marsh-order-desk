"""Historic, already-processed inbox messages, and the spec changes they justify.

Why: the order timeline and the "Ask about this order" box need a past to look
at. Cast orders get a fuller thread (5-10 messages) in which every confirmed
decision is actually said, so each SpecChanges row can quote the message that
decided it. Filler orders get one to three short template messages.

Messages are built from small sentence templates, wrapped in the style of
their channel: emails have greetings and sign-offs, WhatsApp is short with
emoji, phone notes are typed by staff in shorthand.

Every thread keeps events in order: decisions and early questions come before
the quote, deposit and "how's it going?" messages after it, thanks after the
delivery, and "invoice received" after the invoice.
"""
import random
from datetime import date, datetime, time, timedelta

from orderdesk.schema import STATUSES

STAFF = ["Priya", "Tom", "Ellie", "Sam"]
DAY_START = datetime(2026, 12, 16, 7, 0)  # nothing historic may happen after this

# Item fields grouped the way customers tend to decide them, one group per message.
DECISION_GROUPS = [["product", "width_mm", "depth_mm", "height_mm"], ["paint_colour", "stone_top"],
                   ["basin", "taps"], ["waste", "handles"]]
SECOND_ITEM_GROUPS = [["product", "width_mm", "depth_mm", "height_mm", "paint_colour", "stone_top"],
                      ["basin", "taps", "waste", "handles"]]

OPTION_TEMPLATES = {
    "paint_colour": ["Let's go with {value}{label}.", "We've decided on {value}{label}.", "{value}{label}, we love the sample."],
    "stone_top": ["For the top we'd like {value}{label}.", "{value} for the worktop{label}, please."],
    "basin": ["Basin-wise, the {spoken}{label} please.", "We'll have the {spoken}{label}."],
    "taps": ["We've settled on {spoken}{label}.", "Taps: {spoken}{label}."],
    "waste": ["And a {spoken}{label} please.", "Waste: {spoken}{label}."],
    "handles": ["{spoken} handles{label}, please.", "Handles: {spoken}{label}."],
}
SPOKEN_HANDLES = {"Standard": "Standard", "Knurled brass": "Knurled brass", "Leather pull": "Leather pull",
                  "Cup pull black": "Black cup pull"}

CHATTER_EARLY = ["Photos of the space attached, sorry about the mess!", "Thanks for the samples, they came this morning.",
                 "Is there any chance someone could come and measure up?", "Just checking you got my last message?",
                 "We're away next week so no rush on this.", "Could you send the colour card again? My other half wants another look."]
CHATTER_PAID = ["Deposit sent this morning, reference {order_id}.", "Paid the deposit, can you confirm you've got it?"]
CHATTER_MAKING = ["Any idea when it'll be ready?", "How's it coming along? Getting quite excited now!"]
CHATTER_DONE = ["It's all in and it looks amazing, thank you!", "The fitters were brilliant, please pass on our thanks."]
CHATTER_INVOICE = ["Invoice received, will pay this week."]

EMAIL_GREETINGS = ["Hi {staff},", "Hello,", "Hi there,", "Dear Hollins & Marsh,"]
EMAIL_SIGNOFFS = ["Thanks,", "Many thanks,", "Best,", "Kind regards,", "Cheers,"]
WHATSAPP_OPENERS = ["Hi! ", "Morning! ", "", "Hiya! "]
WHATSAPP_ENDINGS = [" 👍", " 😊", "", " 🙏", " x"]
INSTAGRAM_ENDINGS = [" 😍", " 🙌", " ✨", ""]


def as_international(number: str) -> str:
    """"07700 900101" or "+447700900101" -> "+44 7700 900101", how WhatsApp shows senders."""
    digits = "".join(ch for ch in number if ch.isdigit())
    digits = digits[2:] if digits.startswith("44") else digits[1:]
    return f"+44 {digits[:4]} {digits[4:]}"


def channels_for(customer: dict) -> list[str]:
    """The channels we have contact details for (everyone can phone)."""
    channels = ["email"] if customer["email"] else []
    channels += ["whatsapp"] if customer["whatsapp"] else []
    channels += ["instagram"] if customer["instagram"] else []
    return channels + ["phone_note"]


def sender_for(customer: dict, channel: str) -> str:
    """The sender as each channel shows it: address, +44 number or @handle."""
    if channel == "email":
        return customer["email"]
    if channel == "whatsapp":
        return as_international(customer["whatsapp"])
    if channel == "instagram":
        return customer["instagram"]
    return as_international(customer["phone"])


def spoken(value: str) -> str:
    """How a person says a catalogue name: "Deck taps, chrome" -> "chrome deck taps"."""
    if ", " in value:
        name, finish = value.split(", ", 1)
        return f"{finish} {name.lower()}"
    return value.lower()


def size_sentence(item: dict, fields: list[str], label: str, staff: bool) -> str:
    """One sentence for the product and whichever sizes are known."""
    product = item["product"].lower()
    sizes = [f"{item[f]}mm {word}" for f, word in [("width_mm", "wide"), ("depth_mm", "deep"), ("height_mm", "high")]
             if f in fields]
    size_text = ", ".join(sizes[:-1]) + f" and {sizes[-1]}" if len(sizes) > 1 else "".join(sizes)
    if staff:
        return f"confirmed {product}{label} {size_text}".rstrip()
    if size_text:
        return f"We need a {product}{label}, {size_text}."
    return f"We're after a made-to-measure {product}{label}."


def option_sentence(rng: random.Random, field: str, value: str, label: str, staff: bool) -> str:
    """One sentence deciding one option, e.g. "Let's go with Hague Green for the cloakroom."."""
    if staff:
        if field == "handles":
            return f"confirmed {SPOKEN_HANDLES[value].lower()} handles{label}"
        return f"confirmed {spoken(value) if field in ('basin', 'taps', 'waste') else value}{label}"
    said = SPOKEN_HANDLES[value] if field == "handles" else spoken(value)
    template = rng.choice(OPTION_TEMPLATES[field])
    return template.format(value=value, spoken=said, label=label)


def decision_sentences(rng: random.Random, item: dict, fields: list[str], label: str, staff: bool) -> list[tuple[list[str], str]]:
    """(fields decided, sentence) pairs for the decided fields in one group.

    Only the first sentence names the room (" for the cloakroom"); repeating it
    in every sentence reads like a form, not a person.
    """
    pairs = []
    size_fields = [f for f in fields if f in ("product", "width_mm", "depth_mm", "height_mm")]
    if size_fields:
        pairs.append((size_fields, size_sentence(item, size_fields, label, staff)))
    for field in fields:
        if field not in size_fields:
            pairs.append(([field], option_sentence(rng, field, item[field], "" if pairs else label, staff)))
    return pairs


def wrap(rng: random.Random, channel: str, sentences: list[str], customer: dict, order: dict) -> tuple[str, str]:
    """(subject, body) in the style of the channel."""
    first = customer["name"].split()[0]
    text = " ".join(sentences)
    if channel == "email":
        greeting = rng.choice(EMAIL_GREETINGS).format(staff=rng.choice(STAFF[:3]))
        subject = rng.choice([f"Re: {order['project_name']} ({order['order_id']})", order["project_name"],
                              f"Re: {order['project_name']}", "Bathroom furniture"])
        return subject, f"{greeting}\n\n{text}\n\n{rng.choice(EMAIL_SIGNOFFS)}\n{first}"
    if channel == "whatsapp":
        return "", f"{rng.choice(WHATSAPP_OPENERS)}{text}{rng.choice(WHATSAPP_ENDINGS)}"
    if channel == "instagram":
        return "", f"Hey! {text}{rng.choice(INSTAGRAM_ENDINGS)}"
    return "Phone call", f"Spoke to {customer['name']} — {'; '.join(sentences)}. ({rng.choice(STAFF)})"


def message(rng: random.Random, when: datetime, channel: str, customer: dict, order: dict, sentences: list[str]) -> dict:
    """An Inbox row without its ID (IDs are given out in date order later)."""
    subject, body = wrap(rng, channel, sentences, customer, order)
    return {"message_id": "", "received_at": when.strftime("%Y-%m-%d %H:%M"), "channel": channel,
            "sender": sender_for(customer, channel), "sender_name": customer["name"], "subject": subject,
            "body": body, "processed": "yes", "matched_order_id": order["order_id"], "note": ""}


def milestones(order: dict) -> dict:
    """The dates an order's story hangs on: created, quoted, deposit, delivered, invoiced, paid.

    Only created, delivered and the invoice dates are stored; the quote and
    deposit fall at fixed points in between, so they always come in that order.
    Anything that hasn't happened is None.
    """
    stage = STATUSES.index(order["status"])
    created = date.fromisoformat(order["created"])
    delivered = date.fromisoformat(order["delivered"]) if order.get("delivered") else None
    invoice = order.get("invoice") or {}
    end = delivered or DAY_START.date() - timedelta(days=1)
    span = (end - created).days
    quoted = deposit = None
    if stage >= STATUSES.index("Deposit paid"):
        quoted = created + timedelta(days=max(2, span * 4 // 10))
        deposit = quoted + timedelta(days=max(1, span // 10))
    elif stage >= STATUSES.index("Quoted"):
        quoted = created + timedelta(days=max(2, span * 7 // 10))
    issued = date.fromisoformat(invoice["issued"]) if invoice.get("issued") else None
    paid = date.fromisoformat(invoice["paid_date"]) if invoice.get("paid_date") else None
    return {"created": created, "quoted": quoted, "deposit": deposit, "delivered": delivered,
            "issued": issued, "paid": paid}


def phase_windows(order: dict) -> dict[str, tuple[date, date]]:
    """(first day, last day) for each stage of conversation this order has reached."""
    m = milestones(order)
    yesterday = DAY_START.date() - timedelta(days=1)
    windows = {"spec": (m["created"], (m["quoted"] - timedelta(days=1)) if m["quoted"] else yesterday)}
    if m["deposit"]:
        windows["making"] = (m["deposit"], (m["delivered"] - timedelta(days=1)) if m["delivered"] else yesterday)
    if m["delivered"]:
        windows["done"] = (m["delivered"], m["issued"] or yesterday)
    if m["issued"]:
        windows["invoice"] = (m["issued"], m["paid"] or yesterday)
    return windows


def spread(rng: random.Random, first: date, last: date, count: int) -> list[datetime]:
    """`count` times in order, spread across the days from `first` to `last`."""
    span = max((last - first).days, 0)
    times = []
    for n in range(count):
        day = first + timedelta(days=span * n // max(count, 1))
        times.append(datetime.combine(day, time(rng.randint(7, 21), rng.choice([0, 5, 12, 18, 26, 34, 41, 47, 53]))))
    return sorted(times)


def chatter_by_phase(order: dict) -> dict[str, list[str]]:
    """Small talk that fits each stage the order has reached."""
    windows = phase_windows(order)
    pools = {"spec": list(CHATTER_EARLY)}
    if "making" in windows:
        pools["making"] = [line.format(order_id=order["order_id"]) for line in CHATTER_PAID] + CHATTER_MAKING
    if "done" in windows:
        pools["done"] = list(CHATTER_DONE)
    if "invoice" in windows:
        pools["invoice"] = list(CHATTER_INVOICE)
    return pools


def pick_chatter(rng: random.Random, order: dict, count: int) -> dict[str, list[str]]:
    """Choose `count` small-talk lines, filed under the stage each belongs to."""
    pools = chatter_by_phase(order)
    tagged = [(phase, line) for phase, lines in pools.items() for line in lines]
    chosen = rng.sample(tagged, min(count, len(tagged)))
    return {phase: [line for p, line in chosen if p == phase] for phase in pools}


def date_thread(rng: random.Random, order: dict, phases: dict[str, list]) -> list[tuple[datetime, object]]:
    """Give each entry of each phase a time inside that phase's window, in order."""
    dated = []
    for phase, (first, last) in phase_windows(order).items():
        entries = phases.get(phase, [])
        dated += zip(spread(rng, first, last, len(entries)), entries)
    return dated


def item_label(item: dict, items: list[dict]) -> str:
    """" for the cloakroom" when an order has several items, else nothing."""
    if len(items) < 2 or not item["notes"]:
        return ""
    room = item["notes"][0].lower() + item["notes"][1:]  # "Downstairs WC" -> "downstairs WC"
    return f" for the {room}"


def planned_decisions(rng: random.Random, items: list[dict], customer: dict) -> list[tuple]:
    """One (channel, sentences, decisions) entry per group of decided fields."""
    planned = []
    for position, item in enumerate(items):
        groups = DECISION_GROUPS if position == 0 else SECOND_ITEM_GROUPS
        for group in groups:
            decided = [f for f in group if item[f] not in ("", None)]
            if not decided:
                continue
            channel = rng.choice(channels_for(customer))
            pairs = decision_sentences(rng, item, decided, item_label(item, items), channel == "phone_note")
            planned.append((channel, [s for _, s in pairs], [(item, fields, s) for fields, s in pairs]))
    return planned


def cast_thread(rng: random.Random, order: dict, items: list[dict], customer: dict) -> tuple[list[dict], list[dict]]:
    """A 5-10 message thread for a cast order, and the SpecChanges its decisions justify.

    Decisions are all made before the quote, so every change is approved
    before the price is fixed. Each change carries `message_ref` (the
    message's place in the thread) until message IDs are given out.
    """
    decisions = planned_decisions(rng, items, customer)
    chatter_count = min(max(5 - len(decisions), rng.randint(1, 2)), 10 - len(decisions))
    chat_channels = [c for c in channels_for(customer) if c != "phone_note"] or ["phone_note"]
    phases = {phase: [(rng.choice(chat_channels), [line], []) for line in lines]
              for phase, lines in pick_chatter(rng, order, chatter_count).items()}
    spec = list(decisions)  # decisions keep their natural order; small talk drops in between
    for entry in phases.get("spec", []):
        spec.insert(rng.randint(1, len(spec)), entry)  # never before the opening message
    phases["spec"] = spec
    messages, changes = [], []
    for ref, (when, (channel, sentences, decided)) in enumerate(date_thread(rng, order, phases)):
        messages.append(message(rng, when, channel, customer, order, sentences))
        approver = rng.choice(STAFF)  # one person approves everything in a message
        approved = min(when + timedelta(hours=rng.randint(1, 20)), DAY_START)
        for item, fields, sentence in decided:
            for field in fields:
                changes.append({"change_id": "", "order_id": order["order_id"], "item_no": item["item_no"],
                                "field": field, "old_value": "", "new_value": str(item[field]),
                                "source_message_id": "", "quote": sentence, "approved_by": approver,
                                "approved_at": approved.strftime("%Y-%m-%d %H:%M"), "message_ref": ref})
    return messages, changes


def filler_thread(rng: random.Random, order: dict, items: list[dict], customer: dict) -> list[dict]:
    """One to three short messages for a filler order (no spec changes), in order."""
    product = items[0]["product"].lower()
    opening = rng.choice([
        f"We're looking for a made-to-measure {product} for our {order['project_name'].lower()}. Could you send some prices?",
        f"Saw your work at a friend's house and would love a {product} for our {order['project_name'].lower()}.",
        f"Could we get a quote for a {product}? It's for the {order['project_name'].lower()}, we're in {order['delivery_postcode']}.",
    ])
    phases = pick_chatter(rng, order, rng.randint(0, 2))
    phases["spec"] = [opening] + phases.get("spec", [])
    channels = [c for c in channels_for(customer) if c != "phone_note"]
    return [message(rng, when, rng.choice(channels), customer, order, [line])
            for when, line in date_thread(rng, order, phases)]
