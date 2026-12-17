"""The single description of the Google Sheet: tabs, columns, keys and types.

Every other module imports names from here, so a column is spelled in exactly
one place. The Sheet itself is the database; this file is its blueprint.
"""

import math

TABS = {
    "Orders": ["order_id", "customer_id", "partner_id", "created", "status", "project_name", "delivery_postcode", "target_delivery_week", "fitting", "quote_total_inc_vat", "deposit_paid", "notes"],
    "OrderItems": ["order_id", "item_no", "product", "width_mm", "depth_mm", "height_mm", "paint_colour", "stone_top", "basin", "taps", "waste", "handles", "notes"],
    "SpecChanges": ["change_id", "order_id", "item_no", "field", "old_value", "new_value", "source_message_id", "quote", "approved_by", "approved_at"],
    "Customers": ["customer_id", "name", "email", "phone", "instagram", "whatsapp", "postcode", "partner_id"],
    "Inbox": ["message_id", "received_at", "channel", "sender", "sender_name", "subject", "body", "processed", "matched_order_id", "note"],
    "Suggestions": ["suggestion_id", "message_id", "order_id", "item_no", "type", "field", "value", "old_value", "quote", "confidence", "catalogue_check", "quote_ok", "state", "reviewed_by", "reviewed_at", "note"],
    "Drafts": ["draft_id", "order_id", "message_id", "channel", "body", "created_at", "state"],
    "Catalogue": ["category", "name", "code", "price_ex_vat", "weight_kg", "width_band_max_mm", "notes"],
    "OrderAdjustments": ["adjustment_id", "order_id", "description", "amount_ex_vat", "reason", "added_by", "added_at"],
    "Partners": ["partner_id", "name", "type", "commission_rate", "email"],
    "Invoices": ["invoice_no", "order_id", "issued", "net", "vat", "total", "deposit_applied", "balance_due", "paid", "paid_date"],
    "Vans": ["van_id", "name", "load_volume_m3", "max_payload_kg", "tail_lift"],
    "Drivers": ["driver_id", "name", "can_drive", "works_days"],
    "Deliveries": ["plan_week", "day", "van_id", "driver_id", "stop_no", "order_id", "postcode", "est_arrival", "state"],
    "Postcodes": ["district", "lat", "lon", "area_name"],
}

# The columns that together identify one row in each tab (used for updates).
KEYS = {
    "Orders": ("order_id",),
    "OrderItems": ("order_id", "item_no"),
    "SpecChanges": ("change_id",),
    "Customers": ("customer_id",),
    "Inbox": ("message_id",),
    "Suggestions": ("suggestion_id",),
    "Drafts": ("draft_id",),
    "Catalogue": ("code",),
    "OrderAdjustments": ("adjustment_id",),
    "Partners": ("partner_id",),
    "Invoices": ("invoice_no",),
    "Vans": ("van_id",),
    "Drivers": ("driver_id",),
    "Deliveries": ("plan_week", "van_id", "day", "stop_no"),
    "Postcodes": ("district",),
}

INT_COLUMNS = {"item_no", "width_mm", "depth_mm", "height_mm", "width_band_max_mm", "stop_no"}
FLOAT_COLUMNS = {"quote_total_inc_vat", "deposit_paid", "price_ex_vat", "weight_kg", "amount_ex_vat", "commission_rate", "net", "vat", "total", "deposit_applied", "balance_due", "load_volume_m3", "max_payload_kg", "lat", "lon"}

# Columns that hold yes/no. "processed" is only normalised when it is yes/no,
# because the inbox also uses it for other states such as "error".
YES_NO_COLUMNS = {"fitting", "quote_ok", "paid", "tail_lift"}

STATUSES = ["Enquiry", "Spec in progress", "Awaiting customer", "Quoted", "Deposit paid", "In production", "Ready for delivery", "Delivery booked", "Delivered", "Invoiced", "Paid"]
CLOSED_STATUSES = {"Paid"}

# What the factory needs to know about each item before it can be built.
ITEM_FIELDS = ["product", "width_mm", "depth_mm", "height_mm", "paint_colour", "stone_top", "basin", "taps", "waste", "handles"]
REQUIRED_FIELDS = [f for f in ITEM_FIELDS if f != "handles"]  # handles are optional
# Only a vanity unit holds a basin, so only it needs a stone top, basin, taps and waste.
BASIN_FIELDS = ["stone_top", "basin", "taps", "waste"]
NON_BASIN_PRODUCTS = {"tall cabinet", "wall unit", "mirror cabinet"}
FIELD_CATEGORY = {"product": "product", "paint_colour": "paint", "stone_top": "stone", "basin": "basin", "taps": "taps", "waste": "waste", "handles": "handles"}


def required_fields_for(product: str) -> list[str]:
    """The fields that must be filled before this product can be made.

    A blank or unrecognised product gets the full list: until we know what it
    is, we ask for everything rather than skip a decision.
    """
    if " ".join(str(product or "").lower().split()) in NON_BASIN_PRODUCTS:
        return [f for f in REQUIRED_FIELDS if f not in BASIN_FIELDS]
    return list(REQUIRED_FIELDS)


_YES = {"yes", "y", "true"}
_NO = {"no", "n", "false"}


def _yes_no(value):
    """Return "yes"/"no" for yes/no-like values, else None."""
    text = str(value).strip().lower()
    if text in _YES:
        return "yes"
    if text in _NO:
        return "no"
    return None


def _number(value, as_int):
    """Parse a number from Sheet text. Never raises: bad text is returned as is."""
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        # A column formatted as currency comes back as "£1,234.50": drop the
        # pound sign and the thousands commas before reading the number.
        number = float(text.replace("£", "").replace(",", ""))
    except ValueError:
        return text  # keep what the human typed so it can be fixed, not lost
    if not math.isfinite(number):
        return text  # "nan" / "inf" parse as floats but are never real quantities
    if as_int:
        return int(number) if number == int(number) else number
    return number


def item_sort_key(item: dict) -> tuple:
    """Sort items by number. A blank (or hand-typed) item number goes last instead of crashing the sort."""
    number = item["item_no"]
    if isinstance(number, (int, float)):
        return (0, number)
    return (1, 0)


def coerce_row(tab: str, row: dict) -> dict:
    """Tidy one row from the Sheet into the types the code expects.

    Why: Sheets hands back everything as loose text ("600 ", "Yes", ""). Doing
    the clean-up in one place means the rest of the code can trust its types.
    Missing columns are filled in, and extra keys are dropped.
    """
    clean = {}
    for column in TABS[tab]:
        value = row.get(column)
        if column in INT_COLUMNS:
            clean[column] = _number(value, as_int=True)
        elif column in FLOAT_COLUMNS:
            clean[column] = _number(value, as_int=False)
        elif column in YES_NO_COLUMNS or column == "processed":
            # "processed" may also hold "error", which falls through as plain text
            text = "" if value is None else str(value).strip()
            clean[column] = (_yes_no(text) or text) if text else ""
        else:
            clean[column] = "" if value is None else str(value).strip()
    return clean
