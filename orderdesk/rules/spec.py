"""Fixed rules that check every AI suggestion against facts.

Why: the AI reads and drafts, but it never decides what exists or how big
things can be. These small functions do that checking, the same way every time.
"""

from dataclasses import dataclass
from typing import Literal

from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.units import to_mm
from orderdesk.schema import FIELD_CATEGORY, ITEM_FIELDS, required_fields_for

# Sensible sizes in mm: (smallest, largest). Outside these is almost certainly a typo.
DIMENSION_RANGES = {"width_mm": (300, 2400), "depth_mm": (200, 650), "height_mm": (150, 2200)}
BESPOKE_ABOVE_WIDTH_MM = 1800  # widest standard price band
BESPOKE_NOTE = "needs a bespoke price"


@dataclass
class CheckResult:
    status: Literal["ok", "not_in_catalogue", "out_of_range", "unreadable"]
    value: "str | int | None"
    note: str = ""


def _check_dimension(field: str, raw: str) -> CheckResult:
    millimetres = to_mm(raw)
    if millimetres is None:
        return CheckResult("unreadable", None, f"Could not read {raw!r} as a measurement")
    low, high = DIMENSION_RANGES[field]
    if not low <= millimetres <= high:
        return CheckResult("out_of_range", millimetres, f"{millimetres} mm is outside {low}-{high} mm")
    note = BESPOKE_NOTE if field == "width_mm" and millimetres > BESPOKE_ABOVE_WIDTH_MM else ""
    return CheckResult("ok", millimetres, note)


def check_value(catalogue: Catalogue, field: str, raw: str) -> CheckResult:
    """Check one suggested value. Dimensions are converted and range-checked;
    everything else must exist in the catalogue, and is returned under its catalogue name."""
    if field in DIMENSION_RANGES:
        return _check_dimension(field, raw)
    if field not in FIELD_CATEGORY:
        raise ValueError(f"Don't know how to check field {field!r}")
    entry = catalogue.find(FIELD_CATEGORY[field], raw)
    if entry is None:
        return CheckResult("not_in_catalogue", None, f"{raw!r} is not in the catalogue")
    return CheckResult("ok", entry.name)


def _simplify(text: str) -> str:
    """Lower-case, straight quotes, single spaces, no trailing punctuation."""
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(text.lower().split()).rstrip(" .,!?;:")


def quote_in_message(quote: str, body: str) -> bool:
    """True if the AI's quote really appears in the customer's message.

    Why: this catches an AI that paraphrases or invents what the customer said.
    """
    wanted = _simplify(quote or "")
    return bool(wanted) and wanted in _simplify(body or "")


def _is_blank(value: object) -> bool:
    return value is None or str(value).strip() == ""


def missing_fields(item: dict) -> "list[str]":
    """Required fields still empty, in the order the factory sheet lists them.

    What is required depends on the product: a mirror cabinet has no basin.
    """
    required = required_fields_for(item.get("product", ""))
    return [field for field in required if _is_blank(item.get(field))]


def field_states(item: dict, pending: "list[dict]") -> "dict[str, str]":
    """For each item field: pending (a suggestion awaits approval), confirmed or missing.

    A blank field the product doesn't need counts as confirmed: blank
    "handles" means the standard handle, and a mirror cabinet has no basin.
    """
    pending_fields = {suggestion.get("field") for suggestion in pending}
    required = required_fields_for(item.get("product", ""))
    states = {}
    for field in ITEM_FIELDS:
        if field in pending_fields:
            states[field] = "pending"
        elif not _is_blank(item.get(field)) or field not in required:
            states[field] = "confirmed"
        else:
            states[field] = "missing"
    return states
