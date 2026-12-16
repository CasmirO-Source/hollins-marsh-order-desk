"""Invented Hollins & Marsh catalogue, written to the Catalogue tab by the seed.

Prices are pounds ex VAT. Product rows are one per width band; stone weights are
per 1000 mm of width. All names are made up (no real brands).
"""

BANDS = [600, 900, 1200, 1500, 1800]


def _row(category, name, code, price, weight, band=None, notes=""):
    return {"category": category, "name": name, "code": code, "price_ex_vat": float(price),
            "weight_kg": float(weight), "width_band_max_mm": band, "notes": notes}


def _products():
    # name, code prefix, price per band, weight per band
    ranges = [
        ("Vanity unit", "VU", [950, 1350, 1750, 2150, 2600], [32, 46, 62, 78, 95]),
        ("Tall cabinet", "TC", [620, 760, 900, 1040, 1180], [28, 38, 48, 58, 68]),
        ("Wall unit", "WU", [380, 520, 660, 800, 940], [14, 20, 27, 34, 41]),
        ("Mirror cabinet", "MC", [290, 410, 540, 670, 800], [9, 13, 18, 23, 28]),
    ]
    rows = []
    for name, prefix, prices, weights in ranges:
        for band, price, weight in zip(BANDS, prices, weights):
            rows.append(_row("product", name, f"{prefix}-{band}", price, weight, band, f"Made to measure up to {band} mm wide"))
    return rows


def _paints():
    standard = ["Chalk White", "Lamp Black", "Pigeon Grey", "Ochre Field", "Slate Morning", "Oat Milk",
                "Clay Pot", "Sea Salt Blue", "Moss Garden", "Soft Linen", "Harbour Fog"]
    heritage = ["Hague Green", "Library Red", "Deep Damson", "Ironmonger Blue", "Parlour Pink",
                "Bottle Green", "Mustard Gold", "Foxglove"]
    rows = [_row("paint", n, f"PA-{i:02d}", 0, 0, None, "Standard shade") for i, n in enumerate(standard, 1)]
    rows += [_row("paint", n, f"PA-{i:02d}", 120, 0, None, "Heritage shade") for i, n in enumerate(heritage, len(standard) + 1)]
    return rows


def _stone():
    tops = [("Carrara Marble", 420, 28), ("Calacatta Marble", 560, 28), ("Nero Marquina Marble", 520, 28),
            ("Arabescato Marble", 540, 28), ("White Quartz", 310, 26), ("Grey Quartz", 310, 26),
            ("Black Quartz", 330, 26), ("Bath Limestone", 360, 27), ("Portland Limestone", 380, 27),
            ("Honed Slate", 290, 30)]
    return [_row("stone", n, f"ST-{i:02d}", p, w, None, "Weight is per 1000 mm of width") for i, (n, p, w) in enumerate(tops, 1)]


def _basins():
    basins = [("Round countertop basin", 140, 6), ("Oval countertop basin", 150, 7), ("Rectangular countertop basin", 165, 8),
              ("Undermount basin", 180, 8), ("Integrated stone basin", 260, 12), ("Fluted ceramic basin", 210, 9),
              ("Shallow trough basin", 230, 11), ("Small cloakroom basin", 120, 5)]
    return [_row("basin", n, f"BA-{i:02d}", p, w) for i, (n, p, w) in enumerate(basins, 1)]


def _taps():
    taps = [("Bridge taps, polished nickel", 310, 3), ("Bridge taps, brushed brass", 340, 3),
            ("Deck taps, chrome", 190, 2), ("Deck taps, matt black", 220, 2),
            ("Wall taps, brushed brass", 360, 3), ("Wall taps, polished nickel", 330, 3),
            ("Mono mixer, chrome", 150, 2), ("Mono mixer, matt black", 175, 2)]
    return [_row("taps", n, f"TP-{i:02d}", p, w) for i, (n, p, w) in enumerate(taps, 1)]


def _wastes():
    wastes = [("Click-clack waste, chrome", 28), ("Click-clack waste, brass", 38), ("Click-clack waste, black", 34),
              ("Slotted waste", 22), ("Unslotted waste", 22)]
    return [_row("waste", n, f"WA-{i:02d}", p, 0.3) for i, (n, p) in enumerate(wastes, 1)]


def _handles():
    handles = [("Standard", 0, "Included with every unit"), ("Knurled brass", 24, ""), ("Leather pull", 18, ""), ("Cup pull black", 16, "")]
    return [_row("handles", n, f"HA-{i:02d}", p, 0.1, None, notes) for i, (n, p, notes) in enumerate(handles, 1)]


def _services():
    return [_row("service", "Delivery", "SV-DEL", 95, 0, None, "Flat rate per order"),
            _row("service", "Fitting", "SV-FIT", 350, 0, None, "Fitted by our own team")]


CATALOGUE_ROWS: list[dict] = _products() + _paints() + _stone() + _basins() + _taps() + _wastes() + _handles() + _services()
