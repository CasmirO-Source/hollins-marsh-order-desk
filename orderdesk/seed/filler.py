"""Random "filler" customers and orders that make the Sheet feel like a real year of trading.

Why random but seeded: nobody needs to read these 60 orders one by one, but
the screens need volume (a busy production queue, a full delivery week, a
year of invoices). A fixed `random.Random(42)` gives the same filler every run.

What is fixed, not random: how many orders sit in each status, which areas
the "Ready for delivery" orders are in, and which paid orders came from a
partner. Those numbers matter to the demo, so they are never left to chance.
"""
import random
from datetime import date, timedelta

from orderdesk.schema import STATUSES
from orderdesk.seed.reference import PARTNERS, POSTCODES

TODAY = date(2026, 12, 16)
FIRST_CUSTOMER = 16  # C-0001..C-0015 are the hand-written cast
FIRST_ORDER = 1021  # HM-1001..HM-1020 are the hand-written cast
NEW_CUSTOMERS = 45  # the last 15 filler orders are repeat customers coming back for another room

# How many filler orders sit in each status. Billed and delivered orders come
# first, so the repeat customers (orders 46-60) are people we have served before.
FILLER_STATUS_COUNTS = [
    ("Paid", 8), ("Invoiced", 5), ("Delivered", 1), ("Delivery booked", 2), ("Ready for delivery", 10),
    ("In production", 9), ("Deposit paid", 4), ("Quoted", 4), ("Awaiting customer", 6),
    ("Spec in progress", 7), ("Enquiry", 4),
]

# Ready-for-delivery orders all fall in these areas, so the planner has a sensible week.
READY_AREAS = ["South West London", "North Surrey", "Sussex", "Dorking & Reigate"]
PAID_MONTHS = [10, 11, 12]  # paid dates cycle Oct, Nov, Dec 2026

FIRST_NAMES = ["Alice", "Tom", "Rebecca", "Mohammed", "Kate", "Harry", "Zara", "Ian", "Lucy", "Femi", "Joanna",
               "Callum", "Nadia", "Peter", "Imogen", "Arjun", "Megan", "Stuart", "Chloe", "Gareth", "Ines",
               "Rory", "Bethan", "Sanjay", "Helen", "Will", "Amira", "Duncan", "Freya", "Kofi"]
SURNAMES = ["Thornton", "Hughes", "Mistry", "Gallagher", "Pemberton", "Osei", "Fairbairn", "Clarke", "Doyle",
            "Rahman", "Whitaker", "Lowe", "Baxter", "Kowalski", "Sinclair", "Nash", "Ellison", "Chaudhry",
            "Forsyth", "Bramley", "Quinn", "Mercer", "Hollis", "Achebe", "Tennant", "Varga", "Cole", "Lindqvist"]
PROJECTS = ["Family bathroom", "En-suite", "Cloakroom", "Main bathroom", "Shower room", "Guest bathroom",
            "Loft bathroom", "Downstairs WC", "Jack-and-Jill bathroom"]
ROOMS = ["Family bathroom", "En-suite", "Cloakroom", "Guest bathroom"]
ORDER_NOTES = ["", "", "", "Parking permit needed (CPZ).", "Narrow stairs, measure the turn before delivery.",
               "Customer away 21 Dec to 4 Jan.", "Call 30 minutes before arriving.", "Builder on site, ask for Kev.",
               "Dog in the house, keep the front door shut."]
INWARD_LETTERS = "ABDEFGHJLNPQRSTUWXYZ"  # letters used in real inward codes

# Catalogue names used for filler items (all appear in CATALOGUE_ROWS).
PAINTS = ["Chalk White", "Lamp Black", "Pigeon Grey", "Ochre Field", "Slate Morning", "Oat Milk", "Clay Pot",
          "Sea Salt Blue", "Moss Garden", "Soft Linen", "Harbour Fog", "Hague Green", "Library Red",
          "Deep Damson", "Ironmonger Blue", "Parlour Pink", "Bottle Green", "Mustard Gold", "Foxglove"]
STONES = ["Carrara Marble", "Calacatta Marble", "Nero Marquina Marble", "Arabescato Marble", "White Quartz",
          "Grey Quartz", "Black Quartz", "Bath Limestone", "Portland Limestone", "Honed Slate"]
SMALL_BASINS = ["Small cloakroom basin", "Round countertop basin"]
BASINS = ["Round countertop basin", "Oval countertop basin", "Rectangular countertop basin", "Undermount basin",
          "Integrated stone basin", "Fluted ceramic basin", "Shallow trough basin"]
TAPS = ["Bridge taps, polished nickel", "Bridge taps, brushed brass", "Deck taps, chrome", "Deck taps, matt black",
        "Wall taps, brushed brass", "Wall taps, polished nickel", "Mono mixer, chrome", "Mono mixer, matt black"]
WASTES = ["Click-clack waste, chrome", "Click-clack waste, brass", "Click-clack waste, black", "Slotted waste",
          "Unslotted waste"]
HANDLES = ["", "", "Standard", "Knurled brass", "Leather pull", "Cup pull black"]


def filler_statuses() -> list[str]:
    """The 60 filler statuses in a fixed order (see FILLER_STATUS_COUNTS)."""
    return [status for status, count in FILLER_STATUS_COUNTS for _ in range(count)]


def iso_week(day: date) -> str:
    """ISO week like "2027-W01", the format the delivery planner uses."""
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def random_postcode(rng: random.Random, areas: "list[str] | None" = None) -> str:
    """A believable full postcode in one of our districts (optionally only in some areas)."""
    districts = [p["district"] for p in POSTCODES if areas is None or p["area_name"] in areas]
    inward = f"{rng.randint(1, 9)}{rng.choice(INWARD_LETTERS)}{rng.choice(INWARD_LETTERS)}"
    return f"{rng.choice(districts)} {inward}"


def _phone_as_typed(rng: random.Random, number: int) -> str:
    """The same drama-range number, typed the way different staff type it."""
    formats = ["07700 900{:03d}", "07700900{:03d}", "+44 7700 900{:03d}", "+447700900{:03d}"]
    return rng.choice(formats).format(number)


def make_customer(rng: random.Random, index: int, postcode: str, used_emails: set) -> dict:
    """One filler customer. About half use WhatsApp and a quarter Instagram."""
    first, surname = rng.choice(FIRST_NAMES), rng.choice(SURNAMES)
    email = f"{first}.{surname}".lower()
    if email in used_emails:
        email += str(index)
    used_emails.add(email)
    number = 200 + index
    handle = f"@{first}{surname}_home".lower() if rng.random() < 0.25 else ""
    return {"customer_id": f"C-{FIRST_CUSTOMER + index:04d}", "name": f"{first} {surname}",
            "email": f"{email}@{rng.choice(['example.com', 'example.co.uk'])}",
            "phone": _phone_as_typed(rng, number), "instagram": handle,
            "whatsapp": _phone_as_typed(rng, number) if rng.random() < 0.5 else "",
            "postcode": postcode, "partner_id": ""}


def complete_vanity(rng: random.Random, small: bool = False, notes: str = "") -> dict:
    """A vanity unit with every decision made (what an order at "Quoted" or later has)."""
    widths = [500, 550, 600, 650, 700] if small else \
        [500, 600, 650, 700, 800, 900, 1000, 1100, 1200, 1400, 1500, 1600, 1800]
    width = rng.choice(widths)
    cloakroom = width <= 650
    return {"product": "Vanity unit", "width_mm": width,
            "depth_mm": rng.choice([350, 380, 400] if cloakroom else [450, 460, 480, 500, 520, 540]),
            "height_mm": rng.choice([800, 820, 850, 860, 880]),
            "paint_colour": rng.choice(PAINTS), "stone_top": rng.choice(STONES),
            "basin": rng.choice(SMALL_BASINS if cloakroom else BASINS), "taps": rng.choice(TAPS),
            "waste": rng.choice(WASTES), "handles": rng.choice(HANDLES), "notes": notes}


def other_unit(rng: random.Random, notes: str = "", complete: bool = False) -> dict:
    """A tall cabinet, wall unit or mirror cabinet.

    These hold no basin, so stone, basin, taps and waste stay blank (they are
    not required for these products). A `complete` one has its paint chosen.
    """
    product = rng.choice(["Tall cabinet", "Wall unit", "Mirror cabinet"])
    sizes = {"Tall cabinet": ([300, 400, 450, 500], [300, 350, 400], [1600, 1700, 1800, 2000]),
             "Wall unit": ([400, 600, 800, 1000], [200, 250, 300], [400, 500, 600, 700]),
             "Mirror cabinet": ([500, 600, 800, 1000], [200, 220], [600, 700, 800])}
    widths, depths, heights = sizes[product]
    return {"product": product, "width_mm": rng.choice(widths), "depth_mm": rng.choice(depths),
            "height_mm": rng.choice(heights), "paint_colour": rng.choice(PAINTS if complete else PAINTS + [""]),
            "stone_top": "", "basin": "", "taps": "", "waste": "",
            "handles": rng.choice(HANDLES) if complete else "", "notes": notes}


def early_item(rng: random.Random, status: str, notes: str = "") -> dict:
    """An item on an order not yet quoted: some decisions still blank.

    Enquiries know little more than the product; "Spec in progress" has about
    half the answers; "Awaiting customer" is missing just one to three.
    """
    if status != "Enquiry" and rng.random() < 0.25:
        return other_unit(rng, notes)
    item = complete_vanity(rng, notes=notes)
    # Only required fields are blanked, so every early item really is missing something.
    decisions = ["width_mm", "depth_mm", "height_mm", "paint_colour", "stone_top", "basin", "taps", "waste"]
    blanks = {"Enquiry": len(decisions) - rng.randint(0, 1), "Spec in progress": rng.randint(3, 6),
              "Awaiting customer": rng.randint(1, 3)}[status]
    blanked = decisions[-blanks:] if status == "Enquiry" else rng.sample(decisions, blanks)
    for field in blanked:
        item[field] = ""
    return item


def make_items(rng: random.Random, status: str) -> list[dict]:
    """1-4 items, mostly one or two. Room names go in notes when there is more than one."""
    count = 1 if status == "Enquiry" else rng.choice([1, 1, 1, 1, 1, 1, 1, 2, 2, 3, 4])
    rooms = rng.sample(ROOMS, count) if count > 1 else [""]
    quoted = STATUSES.index(status) >= STATUSES.index("Quoted")
    # Units up to 700 mm weigh under 75 kg even with stone, so most of the
    # delivery week fits the two Transits; the cast's HM-1017 needs the Luton.
    small = status == "Ready for delivery"
    if not quoted:
        return [early_item(rng, status, room) for room in rooms]
    # The first item is always the vanity; extra ones are sometimes a cabinet to go with it.
    items = [complete_vanity(rng, small, rooms[0])]
    for room in rooms[1:]:
        items.append(other_unit(rng, room, complete=True) if rng.random() < 0.3 else complete_vanity(rng, small, room))
    return items


def order_dates(rng: random.Random, status: str, paid_index: int) -> dict:
    """Created, delivery week and (for billed orders) invoice dates that fit the status."""
    if status == "Paid":
        month = PAID_MONTHS[paid_index % 3]
        paid = date(2026, month, rng.randint(1, 14 if month == 12 else 28))
        issued = paid - timedelta(days=rng.randint(5, 20))
    elif status == "Invoiced":
        paid, issued = None, TODAY - timedelta(days=rng.randint(2, 30))
    else:
        paid = issued = None
    if issued:
        delivered = issued - timedelta(days=rng.randint(1, 6))
    elif status == "Delivered":
        delivered = TODAY - timedelta(days=rng.randint(2, 12))
    else:
        delivered = None
    week = _week_for(rng, status, delivered)
    days_before = {"Enquiry": (1, 10), "Spec in progress": (7, 40), "Awaiting customer": (14, 50),
                   "Quoted": (20, 50), "Deposit paid": (30, 60), "In production": (40, 80),
                   "Ready for delivery": (60, 100), "Delivery booked": (60, 100)}
    if delivered:
        created = delivered - timedelta(days=rng.randint(55, 110))
    else:
        created = TODAY - timedelta(days=rng.randint(*days_before[status]))
    return {"created": created.isoformat(), "week": week, "delivered": delivered.isoformat() if delivered else "",
            "issued": issued.isoformat() if issued else "", "paid_date": paid.isoformat() if paid else ""}


def _week_for(rng: random.Random, status: str, delivered: "date | None") -> str:
    if delivered:
        return iso_week(delivered)
    if status == "Ready for delivery":
        return "2027-W01"
    if status == "Delivery booked":
        return iso_week(TODAY)
    if status == "In production":
        return f"2027-W{rng.randint(2, 5):02d}"
    if status == "Deposit paid":
        return f"2027-W{rng.randint(4, 8):02d}"
    return ""


def is_referred(status: str, index_in_status: int) -> bool:
    """Which filler orders came from a partner: fixed, so commissions always have data.

    Every other Paid order (their paid months cycle Oct, Nov, Dec, so every month
    has some), one Invoiced order, and a few orders still in progress.
    """
    if status == "Paid":
        return index_in_status % 2 == 0
    return (status, index_in_status) in {("Invoiced", 1), ("In production", 0), ("In production", 5),
                                         ("Spec in progress", 2), ("Ready for delivery", 3)}


def build_filler(rng: random.Random) -> tuple[list[dict], list[dict]]:
    """Filler customers and orders (orders carry their items and invoice dates, like the cast)."""
    customers: list[dict] = []
    orders: list[dict] = []
    used_emails: set = set()
    seen: dict[str, int] = {}
    for number, status in enumerate(filler_statuses()):
        index_in_status = seen.get(status, 0)
        seen[status] = index_in_status + 1
        if number < NEW_CUSTOMERS:
            areas = READY_AREAS if status == "Ready for delivery" else None
            customer = make_customer(rng, number, random_postcode(rng, areas), used_emails)
            customers.append(customer)
        else:
            customer = customers[number - NEW_CUSTOMERS]  # a returning customer
        partner_id = ""
        if is_referred(status, index_in_status):
            partner_id = customer["partner_id"] or rng.choice(PARTNERS)["partner_id"]
            customer["partner_id"] = partner_id
        dates = order_dates(rng, status, index_in_status)
        orders.append({
            "order_id": f"HM-{FIRST_ORDER + number}", "customer_id": customer["customer_id"],
            "partner_id": partner_id or customer["partner_id"], "created": dates["created"], "status": status,
            "project_name": rng.choice(PROJECTS), "delivery_postcode": customer["postcode"],
            "target_delivery_week": dates["week"], "fitting": "yes" if rng.random() < 0.4 else "no",
            "notes": rng.choice(ORDER_NOTES), "items": make_items(rng, status), "delivered": dates["delivered"],
            "invoice": {"issued": dates["issued"], "paid_date": dates["paid_date"]} if dates["issued"] else None,
        })
    return customers, orders
