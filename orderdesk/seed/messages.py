"""Historic, already-processed inbox messages, and the spec changes they justify.

Why: the order timeline and the "Ask about this order" box need a past to look
at. Cast orders get a fuller thread (5-10 messages) in which every confirmed
decision is actually said, so each SpecChanges row can quote the message that
decided it. Filler orders get one to three short template messages.

Messages are built from small sentence templates, wrapped in the style of
their channel: emails have greetings and sign-offs, WhatsApp is short with
emoji, phone notes are typed by staff in shorthand.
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
CHATTER_DONE = ["It's all in and it looks amazing, thank you!", "The fitters were brilliant, please pass on our thanks.",
                "Invoice received, will pay this week."]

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


def thread_times(rng: random.Random, order: dict, count: int) -> list[datetime]:
    """`count` times spread from the order's creation to its invoice (or yesterday)."""
    start = date.fromisoformat(order["created"])
    end = date.fromisoformat(order["invoice"]["issued"]) if order.get("invoice") else DAY_START.date() - timedelta(days=1)
    span = max((end - start).days, 1)
    times = []
    for n in range(count):
        day = start + timedelta(days=int(span * n / count))
        times.append(datetime.combine(day, time(rng.randint(7, 21), rng.choice([0, 5, 12, 18, 26, 34, 41, 47, 53]))))
    return times


def chatter_pool(order: dict) -> list[str]:
    """Small talk that fits how far along the order is."""
    stage = STATUSES.index(order["status"])
    pool = list(CHATTER_EARLY)
    if stage >= STATUSES.index("Deposit paid"):
        pool += [line.format(order_id=order["order_id"]) for line in CHATTER_PAID] + CHATTER_MAKING
    if stage >= STATUSES.index("Delivered"):
        pool += CHATTER_DONE
    return pool


def item_label(item: dict, items: list[dict]) -> str:
    """" for the cloakroom" when an order has several items, else nothing."""
    if len(items) < 2 or not item["notes"]:
        return ""
    room = item["notes"][0].lower() + item["notes"][1:]  # "Downstairs WC" -> "downstairs WC"
    return f" for the {room}"


def cast_thread(rng: random.Random, order: dict, items: list[dict], customer: dict) -> tuple[list[dict], list[dict]]:
    """A 5-10 message thread for a cast order, and the SpecChanges its decisions justify.

    Each change carries `message_ref` (the message's index in the thread) until
    message IDs are given out.
    """
    planned = []  # (channel, sentences, decisions) where decisions = [(item, fields, sentence)]
    for position, item in enumerate(items):
        groups = DECISION_GROUPS if position == 0 else SECOND_ITEM_GROUPS
        for group in groups:
            decided = [f for f in group if item[f] not in ("", None)]
            if not decided:
                continue
            channel = rng.choice(channels_for(customer))
            pairs = decision_sentences(rng, item, decided, item_label(item, items), channel == "phone_note")
            planned.append((channel, [s for _, s in pairs], [(item, fields, s) for fields, s in pairs]))
    chatter = max(5 - len(planned), rng.randint(1, 2))
    chatter = min(chatter, 10 - len(planned))
    customer_channels = [c for c in channels_for(customer) if c != "phone_note"] or ["phone_note"]
    for line in rng.sample(chatter_pool(order), chatter):
        planned.insert(rng.randint(1, len(planned)), (rng.choice(customer_channels), [line], []))
    messages, changes = [], []
    for ref, ((channel, sentences, decisions), when) in enumerate(zip(planned, thread_times(rng, order, len(planned)))):
        messages.append(message(rng, when, channel, customer, order, sentences))
        approver = rng.choice(STAFF)  # one person approves everything in a message
        approved = min(when + timedelta(hours=rng.randint(1, 20)), DAY_START)
        for item, fields, sentence in decisions:
            for field in fields:
                changes.append({"change_id": "", "order_id": order["order_id"], "item_no": item["item_no"],
                                "field": field, "old_value": "", "new_value": str(item[field]),
                                "source_message_id": "", "quote": sentence, "approved_by": approver,
                                "approved_at": approved.strftime("%Y-%m-%d %H:%M"), "message_ref": ref})
    return messages, changes


def filler_thread(rng: random.Random, order: dict, items: list[dict], customer: dict) -> list[dict]:
    """One to three short messages for a filler order (no spec changes)."""
    product = items[0]["product"].lower()
    opening = rng.choice([
        f"We're looking for a made-to-measure {product} for our {order['project_name'].lower()}. Could you send some prices?",
        f"Saw your work at a friend's house and would love a {product} for our {order['project_name'].lower()}.",
        f"Could we get a quote for a {product}? It's for the {order['project_name'].lower()}, we're in {order['delivery_postcode']}.",
    ])
    lines = [opening] + rng.sample(chatter_pool(order), rng.randint(0, 2))
    channels = [c for c in channels_for(customer) if c != "phone_note"]
    times = thread_times(rng, order, len(lines))
    return [message(rng, when, rng.choice(channels), customer, order, [line]) for line, when in zip(lines, times)]
