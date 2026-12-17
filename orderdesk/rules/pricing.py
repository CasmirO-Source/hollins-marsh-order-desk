"""Quotes: the one place prices, VAT and totals are worked out.

Why: money is never left to AI. Everything here is plain Decimal arithmetic on
catalogue prices, so the same order always gives the same quote, to the penny.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.spec import missing_fields
from orderdesk.schema import FIELD_CATEGORY

WIDTH_BANDS = [600, 900, 1200, 1500, 1800]
VAT_RATE = Decimal("0.20")
PENNY = Decimal("0.01")
INVOICE_TOLERANCE = Decimal("1.00")  # how far the Sheet's total may differ from ours
# Option fields that add a line when their catalogue price is above zero.
OPTION_FIELDS = ["paint_colour", "stone_top", "basin", "taps", "waste", "handles"]


@dataclass
class QuoteLine:
    description: str
    amount_ex_vat: Decimal
    item_no: "int | None" = None


@dataclass
class Quote:
    lines: "list[QuoteLine]" = field(default_factory=list)
    net: Decimal = Decimal("0.00")
    vat: Decimal = Decimal("0.00")
    total: Decimal = Decimal("0.00")


class IncompleteSpec(Exception):
    """Some items still lack required fields, so no price can be given yet."""

    def __init__(self, missing: "dict[int, list[str]]") -> None:
        self.missing = missing
        super().__init__(f"Incomplete items: {missing}")


class NeedsBespokePrice(Exception):
    """The item is wider than our widest standard band, so a person must price it."""

    def __init__(self, item_no: int) -> None:
        self.item_no = item_no
        super().__init__(f"Item {item_no} needs a bespoke price")


class QuoteMismatch(Exception):
    """The total typed in the Sheet disagrees with what the app calculates."""

    def __init__(self, sheet_total: Decimal, calculated_total: Decimal) -> None:
        self.sheet_total = sheet_total
        self.calculated_total = calculated_total
        super().__init__(f"Sheet says {sheet_total}, calculated {calculated_total}")


def width_band(width_mm: int) -> "int | None":
    """The smallest price band that fits this width, or None above 1800 mm."""
    for band in WIDTH_BANDS:
        if width_mm <= band:
            return band
    return None


def _money(amount: Decimal) -> Decimal:
    """Round to whole pence, halves going up (0.125 -> 0.13), never to even."""
    return amount.quantize(PENNY, rounding=ROUND_HALF_UP)


def vat_on(net: Decimal) -> Decimal:
    """VAT at 20% of the net total, rounded half-up once, so net + VAT is the exact total."""
    return _money(net * VAT_RATE)


def item_lines(item: dict, catalogue: Catalogue) -> "list[QuoteLine]":
    """Price one item: the product band first, then each option that costs money."""
    item_no = int(item["item_no"])
    missing = missing_fields(item)
    if missing:
        raise IncompleteSpec({item_no: missing})
    if catalogue.find("product", item["product"]) is None:
        # A misspelt product is bad Sheet data, not a job for the bespoke-price route.
        raise ValueError(f"Item {item_no}: product {item['product']!r} is not in the catalogue")
    width = int(item["width_mm"])
    entry = catalogue.product_band(item["product"], width)
    if entry is None:
        raise NeedsBespokePrice(item_no)
    lines = [QuoteLine(f"{entry.name} {entry.width_band_max_mm} ({width} mm)", entry.price_ex_vat, item_no)]
    for option in OPTION_FIELDS:
        value = item.get(option)
        if value is None or str(value).strip() == "":
            continue  # blank handles = standard handle; blank basin on a mirror cabinet = none
        found = catalogue.find(FIELD_CATEGORY[option], str(value))
        if found is None:
            # The pipeline only lets catalogue values in, so this is bad Sheet data: fail loudly.
            raise ValueError(f"Item {item_no}: {option} {value!r} is not in the catalogue")
        if found.price_ex_vat != 0:
            lines.append(QuoteLine(f"{found.name} ({option.replace('_', ' ')})", found.price_ex_vat, item_no))
    return lines


def build_quote(order: dict, items: "list[dict]", adjustments: "list[dict]", catalogue: Catalogue) -> Quote:
    """Price a whole order: items, delivery, optional fitting, then manual adjustments."""
    missing = {int(item["item_no"]): fields for item in items if (fields := missing_fields(item))}
    if missing:
        raise IncompleteSpec(missing)
    lines: list[QuoteLine] = []
    for item in items:
        lines.extend(item_lines(item, catalogue))
    for service in ["Delivery"] + (["Fitting"] if order.get("fitting") == "yes" else []):
        lines.append(QuoteLine(service, catalogue.service(service).price_ex_vat))
    for adjustment in adjustments:
        description = str(adjustment["description"])
        if str(adjustment.get("reason") or "").strip():
            description = f"{description} ({adjustment['reason']})"
        lines.append(QuoteLine(description, Decimal(str(adjustment["amount_ex_vat"]))))
    net = _money(sum((line.amount_ex_vat for line in lines), Decimal("0")))
    vat = vat_on(net)
    return Quote(lines=lines, net=net, vat=vat, total=net + vat)


def check_invoice_allowed(order: dict, quote: Quote) -> None:
    """Refuse to invoice if the Sheet's quoted total is more than £1.00 from ours.

    A blank total is fine: it just means nobody typed one in.
    """
    typed = order.get("quote_total_inc_vat")
    if typed is None or str(typed).strip() == "":
        return
    sheet_total = Decimal(str(typed))
    if abs(sheet_total - quote.total) > INVOICE_TOLERANCE:
        raise QuoteMismatch(sheet_total, quote.total)
