from orderdesk import schema
from orderdesk.schema import coerce_row


def test_every_key_is_a_column():
    for tab, key in schema.KEYS.items():
        for col in key:
            assert col in schema.TABS[tab], f"{tab} key {col} is not a column"
    assert set(schema.KEYS) == set(schema.TABS)


def test_required_fields_exclude_handles():
    assert "handles" not in schema.REQUIRED_FIELDS
    assert set(schema.REQUIRED_FIELDS) == set(schema.ITEM_FIELDS) - {"handles"}


def test_coerce_numbers_from_text():
    assert coerce_row("OrderItems", {"width_mm": "600 "})["width_mm"] == 600
    assert coerce_row("OrderItems", {"width_mm": "600.0"})["width_mm"] == 600
    assert coerce_row("OrderItems", {"width_mm": 600.0})["width_mm"] == 600
    assert coerce_row("OrderItems", {"width_mm": ""})["width_mm"] is None
    assert coerce_row("OrderItems", {"width_mm": "abc"})["width_mm"] == "abc"
    assert coerce_row("Catalogue", {"price_ex_vat": "12.5"})["price_ex_vat"] == 12.5


def test_coerce_yes_no():
    assert coerce_row("Invoices", {"paid": "Yes"})["paid"] == "yes"
    assert coerce_row("Invoices", {"paid": "y"})["paid"] == "yes"
    assert coerce_row("Invoices", {"paid": True})["paid"] == "yes"
    assert coerce_row("Invoices", {"paid": "No"})["paid"] == "no"
    assert coerce_row("Invoices", {"paid": False})["paid"] == "no"
    assert coerce_row("Inbox", {"processed": "YES"})["processed"] == "yes"
    assert coerce_row("Inbox", {"processed": " error "})["processed"] == "error"


def test_coerce_fills_missing_columns():
    row = coerce_row("OrderItems", {"order_id": " HM-1 "})
    assert row["order_id"] == "HM-1"
    assert row["product"] == ""
    assert row["width_mm"] is None
    assert list(row) == schema.TABS["OrderItems"]


def test_coerce_never_raises_on_nan_or_inf():
    for bad in ("nan", "inf", "-inf", "Infinity"):
        assert coerce_row("OrderItems", {"width_mm": bad})["width_mm"] == bad
        assert coerce_row("Catalogue", {"price_ex_vat": bad})["price_ex_vat"] == bad


def test_required_fields_depend_on_the_product():
    basin_fields = ["stone_top", "basin", "taps", "waste"]
    assert schema.BASIN_FIELDS == basin_fields
    assert schema.required_fields_for("Vanity unit") == schema.REQUIRED_FIELDS
    assert schema.required_fields_for("  vanity UNIT ") == schema.REQUIRED_FIELDS
    for product in ["Tall cabinet", "Wall unit", "mirror cabinet"]:
        assert schema.required_fields_for(product) == [f for f in schema.REQUIRED_FIELDS if f not in basin_fields]
    assert schema.required_fields_for("") == schema.REQUIRED_FIELDS  # unknown: ask for everything
    assert schema.required_fields_for("Hot tub") == schema.REQUIRED_FIELDS


def test_coerce_currency_formatted_cells():
    """Someone formats a money column as currency in the Sheet, or types the pound sign."""
    assert coerce_row("Orders", {"quote_total_inc_vat": "£1,234.50"})["quote_total_inc_vat"] == 1234.50
    assert coerce_row("Orders", {"quote_total_inc_vat": " £6,886.00 "})["quote_total_inc_vat"] == 6886.00
    assert coerce_row("OrderAdjustments", {"amount_ex_vat": "-£40"})["amount_ex_vat"] == -40
    assert coerce_row("OrderItems", {"width_mm": "1,200"})["width_mm"] == 1200
    assert coerce_row("Orders", {"quote_total_inc_vat": "£ forty"})["quote_total_inc_vat"] == "£ forty"  # kept to fix
