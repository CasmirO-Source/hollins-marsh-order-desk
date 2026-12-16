"""Contract checks every Store backend must pass.

Each check is a plain function taking a store, so the local-workbook tests and
the Google Sheets tests (Task 3) run exactly the same rules.
"""
from orderdesk.schema import TABS
from orderdesk.store.base import RowNotFound, StaleWrite


def _order(order_id: str, postcode: str = "SW1A 1AA", **extra) -> dict:
    row = {"order_id": order_id, "customer_id": "C-0001", "status": "Enquiry", "delivery_postcode": postcode}
    row.update(extra)
    return row


def check_ensure_tabs_creates_headers(store) -> None:
    store.ensure_tabs()
    for tab in TABS:
        assert store.read(tab) == []
    # Running it again must not disturb existing data.
    store.append("Orders", [_order("HM-1001")])
    store.ensure_tabs()
    assert [r["order_id"] for r in store.read("Orders")] == ["HM-1001"]


def check_append_and_read_roundtrip(store) -> None:
    store.ensure_tabs()
    store.append("OrderItems", [{"order_id": "HM-1001", "item_no": 1, "product": "Vanity", "width_mm": 600, "depth_mm": 450}])
    row = store.read("OrderItems")[0]
    assert row["item_no"] == 1 and isinstance(row["item_no"], int)
    assert row["width_mm"] == 600 and isinstance(row["width_mm"], int)
    assert row["height_mm"] is None  # missing numeric column is blank
    assert row["paint_colour"] == ""  # missing text column is blank


def check_update_changes_only_target_row(store) -> None:
    store.ensure_tabs()
    store.append("Orders", [_order("HM-1001"), _order("HM-1002")])
    store.update("Orders", {"order_id": "HM-1002"}, {"status": "Quoted"})
    rows = {r["order_id"]: r for r in store.read("Orders")}
    assert rows["HM-1002"]["status"] == "Quoted"
    assert rows["HM-1001"]["status"] == "Enquiry"
    assert rows["HM-1002"]["delivery_postcode"] == "SW1A 1AA"  # untouched column


def check_update_with_multi_column_key(store) -> None:
    store.ensure_tabs()
    store.append("OrderItems", [
        {"order_id": "HM-1001", "item_no": 1, "width_mm": 600},
        {"order_id": "HM-1001", "item_no": 2, "width_mm": 700},
        {"order_id": "HM-1002", "item_no": 1, "width_mm": 800},
    ])
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 2}, {"width_mm": 750})
    widths = [(r["order_id"], r["item_no"], r["width_mm"]) for r in store.read("OrderItems")]
    assert widths == [("HM-1001", 1, 600), ("HM-1001", 2, 750), ("HM-1002", 1, 800)]


def check_update_with_matching_expect(store) -> None:
    store.ensure_tabs()
    store.append("OrderItems", [{"order_id": "HM-1001", "item_no": 1, "width_mm": 600, "paint_colour": ""}])
    # "600" (text) equals 600 after coercion, and blank equals None.
    store.update("OrderItems", {"order_id": "HM-1001", "item_no": 1}, {"width_mm": 650}, expect={"width_mm": "600", "paint_colour": None})
    assert store.read("OrderItems")[0]["width_mm"] == 650


def check_update_stale_raises(store) -> None:
    store.ensure_tabs()
    store.append("Orders", [_order("HM-1001", postcode="Old Town")])
    seen = store.read("Orders")[0]["delivery_postcode"]  # what our user was looking at
    assert seen == "Old Town"
    # Someone else changes the cell after we read it.
    store.update("Orders", {"order_id": "HM-1001"}, {"delivery_postcode": "Hague Green"})
    try:
        store.update(
            "Orders",
            {"order_id": "HM-1001"},
            {"delivery_postcode": "New Town"},
            expect={"delivery_postcode": "Old Town"},
        )
    except StaleWrite as error:
        assert error.field == "delivery_postcode"
        assert error.expected == "Old Town"
        assert error.actual == "Hague Green"
    else:
        raise AssertionError("StaleWrite was not raised")
    assert store.read("Orders")[0]["delivery_postcode"] == "Hague Green"  # their edit survived


def check_unknown_column_raises_clear_error(store) -> None:
    store.ensure_tabs()
    store.append("Orders", [_order("HM-1001")])
    calls = {
        "append key": lambda: store.append("Orders", [{"order_id": "HM-1002", "colour": "red"}]),
        "update key": lambda: store.update("Orders", {"orderid": "HM-1001"}, {"status": "Quoted"}),
        "update changes": lambda: store.update("Orders", {"order_id": "HM-1001"}, {"staus": "Quoted"}),
        "update expect": lambda: store.update("Orders", {"order_id": "HM-1001"}, {"status": "Quoted"}, expect={"colour": "red"}),
    }
    bad_names = {"append key": "colour", "update key": "orderid", "update changes": "staus", "update expect": "colour"}
    for label, call in calls.items():
        try:
            call()
        except ValueError as error:
            assert str(error) == f"Unknown column '{bad_names[label]}' in tab 'Orders'", label
        else:
            raise AssertionError(f"ValueError not raised for {label}")
    try:
        store.append("Nope", [{"a": 1}])
    except ValueError as error:
        assert "Nope" in str(error)
    else:
        raise AssertionError("ValueError not raised for unknown tab")
    assert [r["order_id"] for r in store.read("Orders")] == ["HM-1001"]  # nothing written


def check_update_missing_row_raises(store) -> None:
    store.ensure_tabs()
    store.append("Orders", [_order("HM-1001")])
    try:
        store.update("Orders", {"order_id": "HM-9999"}, {"status": "Quoted"})
    except RowNotFound:
        return
    raise AssertionError("RowNotFound was not raised")


def check_next_id(store) -> None:
    store.ensure_tabs()
    assert store.next_id("Customers", "customer_id", "C-", 4) == "C-0001"
    store.append("Orders", [_order("HM-1009"), _order("HM-1042"), _order("HM-1010")])
    assert store.next_id("Orders", "order_id", "HM-", 4) == "HM-1043"


def check_replace_all(store) -> None:
    store.ensure_tabs()
    store.append("Orders", [_order("HM-1001"), _order("HM-1002")])
    store.replace_all("Orders", [_order("HM-2001")])
    assert [r["order_id"] for r in store.read("Orders")] == ["HM-2001"]


def check_hand_typed_cells_coerced(store, write_raw) -> None:
    """write_raw(tab, row_dict) puts untouched text into the backend, as a human would."""
    store.ensure_tabs()
    write_raw("OrderItems", {"order_id": "HM-1001", "item_no": "1", "width_mm": "600 "})
    write_raw("Orders", {"order_id": "HM-1001", "fitting": "Yes"})
    assert store.read("OrderItems")[0]["width_mm"] == 600
    assert store.read("Orders")[0]["fitting"] == "yes"
