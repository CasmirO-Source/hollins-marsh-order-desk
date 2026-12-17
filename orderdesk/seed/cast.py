"""The fixed "cast" of the demo: 15 customers and 20 orders, written by hand.

Why hand-written and not random: the 30 live inbox messages talk about these
exact people and orders ("same taps as last time", "Flat 2 and Flat 3"), so
they must always exist with the same contact details, whatever the random seed.

Every value is invented. Phone numbers are in Ofcom's drama range
(07700 900000-900999) and emails use example.com / example.co.uk. The phone
formats are deliberately mixed, as staff typed them into the Sheet over time.

Blank fields ("") are decisions the customer has not made yet.
"""
from datetime import date

DELIVERED_STATUSES = {"Delivered", "Invoiced", "Paid"}


def _customer(number: int, name: str, email: str, phone: str, postcode: str,
              whatsapp: str = "", instagram: str = "", partner_id: str = "") -> dict:
    return {"customer_id": f"C-{number:04d}", "name": name, "email": email, "phone": phone,
            "instagram": instagram, "whatsapp": whatsapp, "postcode": postcode, "partner_id": partner_id}


def _vanity(width, depth, height, paint="", stone="", basin="", taps="", waste="", handles="", notes="") -> dict:
    """One vanity unit. Dimensions are mm (or "" if not given yet)."""
    return {"product": "Vanity unit", "width_mm": width, "depth_mm": depth, "height_mm": height,
            "paint_colour": paint, "stone_top": stone, "basin": basin, "taps": taps,
            "waste": waste, "handles": handles, "notes": notes}


CAST_CUSTOMERS: list[dict] = [
    _customer(1, "Hannah Whitlock", "hannah.whitlock@example.com", "07700 900101", "SW18 2PT", whatsapp="07700 900101"),
    _customer(2, "Anjali Patel", "anjali.patel@example.co.uk", "07700900102", "KT10 9AB"),
    _customer(3, "James Okonkwo", "james@okonkwolettings.example.co.uk", "+44 7700 900103", "N16 7UJ", whatsapp="+44 7700 900103"),
    _customer(4, "Fiona MacLeod", "fiona.macleod@example.co.uk", "07700 900104", "BN1 6GH"),
    _customer(5, "Oliver Brandt", "oliver.brandt@example.com", "07700 900105", "GU7 1QX", whatsapp="07700 900105"),
    _customer(6, "Sophie Lambert", "sophie.lambert@example.com", "07700 900106", "SW4 0LD", instagram="@sophie.lambert.home"),
    _customer(7, "Ruth Ashworth", "ruth.ashworth@example.co.uk", "07700 900107", "RH4 2HU", partner_id="P-01"),
    _customer(8, "Marcus Webb", "marcus.webb@example.com", "07700 900108", "TN13 3SE", whatsapp="+447700900108"),
    _customer(9, "Grace Adeyemi", "grace.adeyemi@example.co.uk", "07700 900109", "SE22 8EW"),
    _customer(10, "Niall Brennan", "niall.brennan@example.com", "07700 900110", "RG1 5HE", whatsapp="07700 900110"),
    _customer(11, "Eleanor Hartley-Bowes", "eleanor.hb@example.co.uk", "07700 900111", "AL5 2JQ", whatsapp="07700 900111"),
    _customer(12, "Ben Carter", "ben.carter@example.com", "07700 900112", "GU21 4XR", whatsapp="07700 900112"),
    _customer(13, "Laura Finch", "laura.finch@example.co.uk", "07700 900113", "W4 3PN"),
    _customer(14, "Rajesh Kumar", "raj.kumar@example.com", "07700 900114", "KT1 2RT", whatsapp="07700 900114", partner_id="P-04"),
    _customer(15, "Charlotte Dunmore", "charlotte.dunmore@example.co.uk", "07700 900115", "RH2 9AW"),
]


def _order(number: int, customer: int, status: str, project: str, created: str, postcode: str,
           items: list[dict], week: str = "", fitting: str = "no", partner_id: str = "",
           notes: str = "", invoice: "dict | None" = None) -> dict:
    """One order. `invoice` holds the issued and paid dates for Invoiced/Paid orders.

    Delivered orders are taken to have arrived on the Wednesday of their delivery week.
    """
    delivered = ""
    if status in DELIVERED_STATUSES:
        year, number_of_week = week.split("-W")
        delivered = date.fromisocalendar(int(year), int(number_of_week), 3).isoformat()
    return {"order_id": f"HM-{number}", "customer_id": f"C-{customer:04d}", "partner_id": partner_id,
            "created": created, "status": status, "project_name": project, "delivery_postcode": postcode,
            "target_delivery_week": week, "fitting": fitting, "notes": notes, "items": items,
            "delivered": delivered, "invoice": invoice}


CAST_ORDERS: list[dict] = [
    _order(1001, 1, "Spec in progress", "Family bathroom", "2026-11-18", "SW18 2PT", fitting="yes",
           notes="Third-floor flat, no lift. Tight turn on the stairs.",
           items=[_vanity(1000, 460, 850, basin="Round countertop basin", taps="Deck taps, chrome")]),
    _order(1002, 2, "Awaiting customer", "Main en-suite", "2026-10-29", "KT10 9AB", fitting="yes",
           notes="Wants it in before her mother visits in February.",
           items=[_vanity("", "", "", paint="Soft Linen", waste="Click-clack waste, chrome")]),
    _order(1003, 3, "Spec in progress", "Flat 2 bathroom, Albion Road", "2026-11-25", "N16 8LQ",
           notes="Rental flat. Keys from the letting agent on Albion Road.",
           items=[_vanity(800, 450, 850, stone="White Quartz", basin="Rectangular countertop basin")]),
    _order(1004, 3, "Awaiting customer", "Flat 3 bathroom, Albion Road", "2026-11-25", "N16 8LQ",
           notes="Rental flat. Same building as HM-1003.",
           items=[_vanity(700, 450, 850, stone="White Quartz", basin="Rectangular countertop basin")]),
    _order(1005, 4, "Spec in progress", "Ground-floor cloakroom", "2026-12-01", "BN1 6GH",
           items=[_vanity("", "", "", paint="Hague Green", stone="Bath Limestone", basin="Small cloakroom basin")]),
    _order(1006, 5, "Paid", "Main bathroom", "2026-06-22", "GU7 1QX", week="2026-W39", fitting="yes",
           invoice={"issued": "2026-09-28", "paid_date": "2026-10-09"},
           items=[_vanity(1200, 500, 850, "Slate Morning", "Carrara Marble", "Undermount basin",
                          "Bridge taps, brushed brass", "Click-clack waste, brass", "Knurled brass")]),
    _order(1007, 5, "Spec in progress", "Guest en-suite", "2026-11-30", "GU7 1QX", fitting="yes",
           items=[_vanity(700, 450, 850, stone="Grey Quartz", basin="Oval countertop basin")]),
    _order(1008, 6, "Awaiting customer", "Loft shower room", "2026-11-10", "SW4 0LD",
           items=[_vanity(900, 480, 820, stone="Nero Marquina Marble", basin="Round countertop basin",
                          taps="Deck taps, matt black", waste="Click-clack waste, black")]),
    _order(1009, 7, "Spec in progress", "Master en-suite", "2026-11-20", "RH4 2HU", fitting="yes", partner_id="P-01",
           notes="Designer: Clara Fenwick (Studio Fenwick). Copy her in on everything.",
           items=[_vanity(1400, 500, 850, basin="Undermount basin")]),
    _order(1010, 8, "Delivery booked", "Main bathroom", "2026-08-28", "TN13 3SE", week="2026-W51", fitting="yes",
           notes="Tiler starts Mon 21 Dec. Gravel drive, park on the road.",
           items=[_vanity(1500, 500, 850, "Pigeon Grey", "Arabescato Marble", "Undermount basin",
                          "Wall taps, polished nickel", "Click-clack waste, chrome", "Knurled brass", "Main bathroom"),
                  _vanity(600, 400, 800, "Pigeon Grey", "White Quartz", "Small cloakroom basin",
                          "Mono mixer, chrome", "Click-clack waste, chrome", notes="Cloakroom")]),
    _order(1011, 9, "Quoted", "Bathroom refit", "2026-10-20", "SE22 8EW", fitting="yes",
           items=[_vanity(1200, 500, 850, "Deep Damson", "Calacatta Marble", "Undermount basin",
                          "Bridge taps, polished nickel", "Click-clack waste, chrome", "Knurled brass", "Main bathroom"),
                  _vanity(550, 380, 800, "Deep Damson", "Calacatta Marble", "Small cloakroom basin",
                          "Mono mixer, chrome", "Click-clack waste, chrome", notes="Downstairs WC")]),
    _order(1012, 10, "Spec in progress", "Family bathroom", "2026-11-28", "RG1 5HE",
           items=[_vanity("", 480, "", stone="Black Quartz")]),
    _order(1013, 11, "Spec in progress", "Cloakroom", "2026-11-16", "AL5 2JQ",
           items=[_vanity(600, 400, 800, "Hague Green", "Carrara Marble", "Small cloakroom basin", "Mono mixer, chrome")]),
    _order(1014, 12, "Spec in progress", "En-suite", "2026-12-08", "GU21 4XR",
           items=[_vanity("", "", "", paint="Harbour Fog")]),
    _order(1015, 13, "Delivered", "Family bathroom and en-suite", "2026-08-04", "W4 3PN", week="2026-W49", fitting="yes",
           items=[_vanity(1400, 500, 850, "Chalk White", "Arabescato Marble", "Undermount basin",
                          "Bridge taps, polished nickel", "Click-clack waste, chrome", "Knurled brass", "Family bathroom"),
                  _vanity(800, 450, 850, "Chalk White", "White Quartz", "Oval countertop basin",
                          "Deck taps, chrome", "Click-clack waste, chrome", notes="En-suite")]),
    _order(1016, 14, "Delivered", "Main bathroom", "2026-08-19", "KT1 2RT", week="2026-W50", fitting="yes", partner_id="P-04",
           items=[_vanity(1800, 540, 850, "Lamp Black", "Calacatta Marble", "Integrated stone basin",
                          "Wall taps, brushed brass", "Click-clack waste, brass", "Knurled brass")]),
    _order(1017, 15, "Ready for delivery", "Principal bathroom", "2026-09-14", "RH2 9AW", week="2027-W01", fitting="yes",
           notes="Steep drive. Use the side gate.",
           items=[_vanity(1500, 520, 860, "Bottle Green", "Calacatta Marble", "Integrated stone basin",
                          "Bridge taps, brushed brass", "Click-clack waste, brass", "Knurled brass", "Principal bathroom"),
                  _vanity(600, 400, 800, "Bottle Green", "Honed Slate", "Small cloakroom basin",
                          "Mono mixer, matt black", "Click-clack waste, black", notes="Cloakroom")]),
    _order(1018, 11, "Paid", "Main bathroom", "2026-06-03", "AL5 2JQ", week="2026-W44", fitting="yes",
           invoice={"issued": "2026-10-30", "paid_date": "2026-11-12"},
           items=[_vanity(1600, 520, 850, "Soft Linen", "Portland Limestone", "Shallow trough basin",
                          "Wall taps, polished nickel", "Unslotted waste", "Leather pull")]),
    _order(1019, 6, "Paid", "Kids' bathroom", "2026-08-12", "SW4 0LD", week="2026-W47",
           invoice={"issued": "2026-11-24", "paid_date": "2026-12-04"},
           items=[_vanity(1000, 460, 800, "Sea Salt Blue", "White Quartz", "Rectangular countertop basin",
                          "Mono mixer, chrome", "Click-clack waste, chrome", "Cup pull black")]),
    _order(1020, 7, "Paid", "Boot room cloakroom", "2026-07-15", "RH4 2HU", week="2026-W48", partner_id="P-01",
           invoice={"issued": "2026-11-30", "paid_date": "2026-12-11"},
           items=[_vanity(600, 400, 800, "Moss Garden", "Honed Slate", "Small cloakroom basin",
                          "Wall taps, brushed brass", "Click-clack waste, brass", "Leather pull")]),
]

# Two delivered orders whose quote in the Sheet was typed over by hand (£40 too
# high), so the invoice page can show its "totals don't match" block.
MISMATCHED_QUOTE_ORDERS: tuple[str, str] = ("HM-1015", "HM-1016")

# One manual price line, to show how one-off prices are added visibly.
CAST_ADJUSTMENTS: list[dict] = [
    {"adjustment_id": "A-0001", "order_id": "HM-1011", "description": "Cut-out for towel radiator pipework",
     "amount_ex_vat": 85.0, "reason": "Pipes come up through the plinth", "added_by": "Priya",
     "added_at": "2026-11-26 14:10"},
]
