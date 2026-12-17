"""Tests for the weekly delivery planner, using tiny hand-made fixtures."""
import pytest

from orderdesk.delivery.planner import (
    confirm_plan, haversine_km, item_load, move_order, plan_week, postcode_district,
)
from orderdesk.rules.catalogue import Catalogue
from orderdesk.store import LocalStore

WEEK = "2027-W01"

CATALOGUE = Catalogue.from_rows([
    {"category": "product", "name": "Vanity unit", "code": "VU-600", "price_ex_vat": 900, "weight_kg": 30, "width_band_max_mm": 600},
    {"category": "product", "name": "Vanity unit", "code": "VU-1800", "price_ex_vat": 2600, "weight_kg": 95, "width_band_max_mm": 1800},
    {"category": "product", "name": "Tall cabinet", "code": "TC-600", "price_ex_vat": 600, "weight_kg": 28, "width_band_max_mm": 600},
    {"category": "stone", "name": "Slab", "code": "ST-01", "price_ex_vat": 300, "weight_kg": 20, "width_band_max_mm": None},
    {"category": "basin", "name": "Big basin", "code": "BA-01", "price_ex_vat": 200, "weight_kg": 10, "width_band_max_mm": None},
])

# GU2 and GU3 are near the workshop (area "Guildford"); KT1 is further out.
POSTCODES = [
    {"district": "GU2", "lat": 51.24, "lon": -0.60, "area_name": "Guildford"},
    {"district": "GU3", "lat": 51.25, "lon": -0.62, "area_name": "Guildford"},
    {"district": "KT1", "lat": 51.41, "lon": -0.30, "area_name": "Kingston"},
    {"district": "BN1", "lat": 50.83, "lon": -0.14, "area_name": "Brighton"},
]
VANS = [
    {"van_id": "V1", "name": "Small", "load_volume_m3": 1.0, "max_payload_kg": 200.0, "tail_lift": "no"},
    {"van_id": "V2", "name": "Lifty", "load_volume_m3": 10.0, "max_payload_kg": 1000.0, "tail_lift": "yes"},
]
DRIVERS = [{"driver_id": "DR1", "name": "Dean", "can_drive": "V1", "works_days": "Mon,Tue,Wed,Thu,Fri"}]
# A second driver so that both vans have a driver every day.
TWO_DRIVERS = DRIVERS + [{"driver_id": "DR2", "name": "Marek", "can_drive": "V2", "works_days": "Mon,Tue,Wed,Thu,Fri"}]


def order(order_id, postcode="GU2 4AB", status="Ready for delivery", week=WEEK):
    return {"order_id": order_id, "customer_id": "C-0001", "status": status,
            "delivery_postcode": postcode, "target_delivery_week": week}


def item(order_id, width=600, depth=450, height=850, product="Vanity unit", stone="Slab", basin="Big basin", item_no=1):
    return {"order_id": order_id, "item_no": item_no, "product": product, "width_mm": width,
            "depth_mm": depth, "height_mm": height, "stone_top": stone, "basin": basin}


def plan(orders, items, vans=VANS, drivers=DRIVERS, postcodes=POSTCODES):
    return plan_week(WEEK, orders, items, [], vans, drivers, postcodes, CATALOGUE)


def find_stop(result, order_id):
    for van_day in result.van_days:
        for stop in van_day.stops:
            if stop.order_id == order_id:
                return van_day, stop
    raise AssertionError(f"{order_id} not placed")


def test_item_load_exact():
    volume, weight = item_load(item("HM-1"), CATALOGUE)
    assert volume == pytest.approx(0.6 * 0.45 * 0.85 * 1.3)
    assert weight == pytest.approx(30 + 20 * 0.6 + 10)


def test_item_load_blank_stone_and_basin_weigh_nothing():
    _, weight = item_load(item("HM-1", product="Tall cabinet", stone="", basin=None), CATALOGUE)
    assert weight == 28


def test_item_load_missing_dimension_raises():
    with pytest.raises(ValueError):
        item_load(item("HM-1", height=None), CATALOGUE)


def test_postcode_district():
    assert postcode_district("GU1 4AB") == "GU1"
    assert postcode_district("gu14ab") == "GU1"
    assert postcode_district(" kt1  2cd ") == "KT1"


def test_haversine_london_to_guildford():
    assert haversine_km((51.5074, -0.1278), (51.2362, -0.5704)) == pytest.approx(43, abs=2)


def test_capacity_respected_third_big_order_spills_to_next_day():
    # Each order is about 1.3 * 1.2 * 0.6 * 1.0 = 0.94 m3. Only the Small van
    # (1 m3) is drivable, so one order per day.
    drivers = [{"driver_id": "DR1", "name": "D", "can_drive": "V1", "works_days": "Mon,Tue,Wed"}]
    orders = [order(f"HM-{n}") for n in (1, 2, 3)]
    items = [item(o["order_id"], width=600, depth=1200, height=1000, stone="", basin="") for o in orders]
    result = plan(orders, items, drivers=drivers)
    days = sorted(find_stop(result, o["order_id"])[0].day for o in orders)
    assert days == ["Mon", "Tue", "Wed"]
    assert result.unplaced == []


def test_no_space_left_goes_to_unplaced():
    drivers = [{"driver_id": "DR1", "name": "D", "can_drive": "V1", "works_days": "Mon"}]
    orders = [order("HM-1"), order("HM-2")]
    items = [item(o["order_id"], width=600, depth=1200, height=1000, stone="", basin="") for o in orders]
    result = plan(orders, items, drivers=drivers)
    assert len(result.unplaced) == 1
    assert result.unplaced[0][1] == "no space left this week"


def test_heavy_item_only_on_tail_lift_van():
    # 1800 wide vanity: 95 + 20*1.8 + 10 = 141 kg, over the 75 kg limit.
    result = plan([order("HM-1")], [item("HM-1", width=1800)], drivers=TWO_DRIVERS)
    assert find_stop(result, "HM-1")[0].van_id == "V2"


def test_heavy_item_with_no_tail_lift_van_is_unplaced():
    result = plan([order("HM-1")], [item("HM-1", width=1800)], vans=[VANS[0]])
    assert result.unplaced == [("HM-1", "too heavy for any van without tail-lift")]


def test_bespoke_width_uses_1800_band_and_warns():
    result = plan([order("HM-1")], [item("HM-1", width=2000)], drivers=TWO_DRIVERS)
    van_day, stop = find_stop(result, "HM-1")
    assert stop.weight == pytest.approx(95 + 20 * 2.0 + 10)
    assert "bespoke size: weight estimated" in van_day.warnings


def test_driver_who_does_not_work_friday_never_gets_friday():
    drivers = [{"driver_id": "DR2", "name": "Marek", "can_drive": "V1,V2", "works_days": "Mon,Tue,Wed,Thu"}]
    result = plan([order("HM-1")], [item("HM-1")], drivers=drivers)
    assert all(vd.day != "Fri" for vd in result.van_days)
    assert {vd.day for vd in result.van_days} == {"Mon", "Tue", "Wed", "Thu"}


def test_each_driver_drives_one_van_per_day_in_van_id_order():
    result = plan([], [])
    monday = [vd for vd in result.van_days if vd.day == "Mon"]
    assert [(vd.van_id, vd.driver_id) for vd in monday] == [("V1", "DR1")]


def test_van_without_a_driver_is_not_available():
    drivers = [{"driver_id": "DR1", "name": "D", "can_drive": "V2", "works_days": "Mon"}]
    result = plan([], [], drivers=drivers)
    assert [(vd.day, vd.van_id) for vd in result.van_days] == [("Mon", "V2")]


def test_unknown_postcode_is_unplaced_with_reason():
    result = plan([order("HM-1", postcode="ZZ9 9ZZ")], [item("HM-1")])
    assert result.unplaced == [("HM-1", "postcode not in Postcodes tab")]


def test_missing_dimensions_is_unplaced_with_reason():
    o = order("HM-1")
    result = plan([o], [item("HM-1", item_no=1), item("HM-1", item_no=2, depth=None)])
    assert result.unplaced == [("HM-1", "missing dimensions on item 2")]


def test_only_ready_orders_for_this_week_are_planned():
    orders = [order("HM-1"), order("HM-2", status="In production"), order("HM-3", week="2027-W02")]
    items = [item(o["order_id"]) for o in orders]
    result = plan(orders, items)
    assert [s.order_id for vd in result.van_days for s in vd.stops] == ["HM-1"]
    assert result.unplaced == []


def test_same_area_orders_share_a_van_and_stops_go_nearest_first():
    # GU3 is further from the workshop than GU2, so GU2 comes first.
    orders = [order("HM-1", "GU3 1AA"), order("HM-2", "GU2 1AA")]
    items = [item("HM-1"), item("HM-2")]
    result = plan(orders, items)
    van_day, _ = find_stop(result, "HM-1")
    assert [s.order_id for s in van_day.stops] == ["HM-2", "HM-1"]
    assert find_stop(result, "HM-2")[0] is van_day


def test_etas_start_at_eight_plus_travel_then_forty_minutes_per_stop():
    result = plan([order("HM-1", "GU2 1AA"), order("HM-2", "GU3 1AA")], [item("HM-1"), item("HM-2")])
    van_day, first = find_stop(result, "HM-1")
    stops = van_day.stops
    km = haversine_km((51.2362, -0.5704), (51.24, -0.60)) * 1.3
    minutes = round(km / 45 * 60)
    assert stops[0].eta == f"{(8 * 60 + minutes) // 60:02d}:{(8 * 60 + minutes) % 60:02d}"
    assert stops[0].eta < stops[1].eta


def test_different_areas_do_not_share_a_van_day_with_stops_already_there():
    # First-fit puts Kingston in the first empty van-day; Guildford (closer) is sorted first.
    result = plan([order("HM-1", "KT1 1AA"), order("HM-2", "GU2 1AA")], [item("HM-1"), item("HM-2")])
    assert find_stop(result, "HM-2")[0] is not find_stop(result, "HM-1")[0]


def test_warnings_two_person_lift_and_over_90_percent():
    # 600 vanity with stone and basin is 52 kg: above 40, so two people.
    result = plan([order("HM-1")], [item("HM-1")])
    assert "two-person lift" in find_stop(result, "HM-1")[0].warnings
    # Fill most of the 1 m3 van: 0.6*1.2*1.1*1.3 = 1.03 -> too big; use 0.95.
    result = plan([order("HM-2")], [item("HM-2", width=600, depth=1200, height=1000, stone="", basin="")],
                  vans=[VANS[0]])
    assert "over 90% full" in find_stop(result, "HM-2")[0].warnings


def test_move_order_over_capacity_adds_warning_and_keeps_old_plan():
    orders = [order("HM-1"), order("HM-2")]
    items = [item("HM-1", width=600, depth=1200, height=1000, stone="", basin=""),
             item("HM-2", width=600, depth=1200, height=1000, stone="", basin="")]
    original = plan(orders, items)
    source, _ = find_stop(original, "HM-2")
    moved = move_order(original, "HM-2", "Mon", "V1")
    van_day, _ = find_stop(moved, "HM-2")
    assert (van_day.day, van_day.van_id) == ("Mon", "V1")
    assert any(w.startswith("over capacity") for w in van_day.warnings)
    # the original plan is untouched
    assert find_stop(original, "HM-2")[0].day == source.day
    assert not any(w.startswith("over capacity") for vd in original.van_days for w in vd.warnings)


def test_move_order_recomputes_old_van_day():
    original = plan([order("HM-1")], [item("HM-1")])
    moved = move_order(original, "HM-1", "Tue", "V1")
    old = [vd for vd in moved.van_days if vd.day == "Mon" and vd.van_id == "V1"][0]
    assert old.stops == [] and old.volume_used == 0 and old.warnings == []


def test_move_order_from_unplaced():
    original = plan([order("HM-1", postcode="ZZ9 9ZZ")], [item("HM-1")])
    # a bad postcode has no coordinates, so it cannot be placed
    with pytest.raises(ValueError):
        move_order(original, "HM-1", "Mon", "V1")
    full = plan([order("HM-2"), order("HM-3")],
                [item("HM-2", width=600, depth=1200, height=1000, stone="", basin=""),
                 item("HM-3", width=600, depth=1200, height=1000, stone="", basin="")],
                drivers=[{"driver_id": "DR1", "name": "D", "can_drive": "V1", "works_days": "Mon"}])
    assert len(full.unplaced) == 1
    left = full.unplaced[0][0]
    moved = move_order(full, left, "Mon", "V1")
    assert moved.unplaced == []
    assert find_stop(moved, left)[0].driver_id == "DR1"


def test_move_order_unknown_values_raise():
    original = plan([order("HM-1")], [item("HM-1")])
    with pytest.raises(ValueError):
        move_order(original, "HM-9", "Mon", "V1")
    with pytest.raises(ValueError):
        move_order(original, "HM-1", "Sun", "V1")
    with pytest.raises(ValueError):
        move_order(original, "HM-1", "Mon", "V9")


@pytest.fixture
def store(tmp_path):
    store = LocalStore(tmp_path / "t.xlsx")
    store.ensure_tabs()
    return store


def ready_orders(store, ids, status="Ready for delivery"):
    store.append("Orders", [order(i, status=status) for i in ids])


OTHER_WEEK_ROW = {"plan_week": "2026-W52", "day": "Mon", "van_id": "V1", "driver_id": "DR1", "stop_no": 1,
                  "order_id": "HM-0", "postcode": "GU2 1AA", "est_arrival": "09:00", "state": "confirmed"}


def test_confirm_plan_writes_rows_and_statuses_and_keeps_other_weeks(store):
    ready_orders(store, ["HM-1", "HM-2"])
    store.append("Deliveries", [OTHER_WEEK_ROW])
    result = plan([order("HM-1"), order("HM-2", "GU3 1AA")], [item("HM-1"), item("HM-2")])
    skipped = confirm_plan(store, result)
    assert skipped == []
    rows = store.read("Deliveries")
    assert {r["order_id"] for r in rows} == {"HM-0", "HM-1", "HM-2"}
    new = [r for r in rows if r["order_id"] == "HM-2"][0]
    assert (new["plan_week"], new["state"], new["driver_id"], new["postcode"]) == (WEEK, "confirmed", "DR1", "GU3 1AA")
    assert new["stop_no"] == 2 and new["est_arrival"]
    assert {o["order_id"]: o["status"] for o in store.read("Orders")} == {"HM-1": "Delivery booked", "HM-2": "Delivery booked"}


def test_confirm_plan_skips_orders_whose_status_changed(store):
    ready_orders(store, ["HM-1"])
    store.append("Orders", [order("HM-2", status="Cancelled")])
    result = plan([order("HM-1"), order("HM-2")], [item("HM-1"), item("HM-2")])
    skipped = confirm_plan(store, result)
    assert skipped == ["HM-2"]
    assert [r["order_id"] for r in store.read("Deliveries")] == ["HM-1"]
    statuses = {o["order_id"]: o["status"] for o in store.read("Orders")}
    assert statuses == {"HM-1": "Delivery booked", "HM-2": "Cancelled"}


def test_confirm_plan_skips_an_order_deleted_from_the_sheet_and_books_the_rest(store):
    ready_orders(store, ["HM-1", "HM-2"])
    result = plan([order("HM-1"), order("HM-2"), order("HM-3")], [item("HM-1"), item("HM-2"), item("HM-3")])
    # HM-3 was in the plan but someone deleted its row before Confirm was pressed.
    skipped = confirm_plan(store, result)
    assert skipped == ["HM-3"]
    rows = store.read("Deliveries")
    assert [r["order_id"] for r in rows] == ["HM-1", "HM-2"]
    assert [r["stop_no"] for r in rows] == [1, 2]  # no gap where HM-3 would have been


def test_confirm_plan_checks_every_order_before_writing_anything(store, monkeypatch):
    """Orders are read once and the skipped ones set aside first, so no write
    happens for a plan whose orders can't be found."""
    store.append("Orders", [order("HM-1", status="Cancelled")])
    result = plan([order("HM-1"), order("HM-2")], [item("HM-1"), item("HM-2")])  # HM-2 is not in the Sheet
    writes = []
    monkeypatch.setattr(store, "update", lambda *args, **kwargs: writes.append(args))
    assert confirm_plan(store, result) == ["HM-1", "HM-2"]
    assert writes == []
    assert store.read("Deliveries") == []


def test_confirm_plan_refuses_a_week_that_already_has_deliveries(store):
    ready_orders(store, ["HM-1"])
    store.append("Deliveries", [{**OTHER_WEEK_ROW, "plan_week": WEEK, "order_id": "OLD"}])
    result = plan([order("HM-1")], [item("HM-1")])
    with pytest.raises(ValueError, match="already has deliveries"):
        confirm_plan(store, result)
    assert [r["order_id"] for r in store.read("Deliveries")] == ["OLD"]  # left as it was
    assert store.read("Orders")[0]["status"] == "Ready for delivery"


# The seed's shape: V3 is the only tail-lift van and the drivers have different options.
SEED_VANS = [
    {"van_id": "V1", "name": "A", "load_volume_m3": 6.0, "max_payload_kg": 800.0, "tail_lift": "no"},
    {"van_id": "V2", "name": "B", "load_volume_m3": 9.5, "max_payload_kg": 1100.0, "tail_lift": "no"},
    {"van_id": "V3", "name": "Luton", "load_volume_m3": 19.0, "max_payload_kg": 1000.0, "tail_lift": "yes"},
]
SEED_DRIVERS = [
    {"driver_id": "DR1", "name": "Dean", "can_drive": "V1,V2,V3", "works_days": "Mon,Tue,Wed,Thu,Fri"},
    {"driver_id": "DR2", "name": "Marek", "can_drive": "V1,V2", "works_days": "Mon,Tue,Wed,Thu"},
    {"driver_id": "DR3", "name": "Sam", "can_drive": "V1,V2,V3", "works_days": "Fri"},
]


def test_tail_lift_van_gets_a_driver_first():
    result = plan([], [], vans=SEED_VANS, drivers=SEED_DRIVERS)
    by_day = {d: {vd.van_id: vd.driver_id for vd in result.van_days if vd.day == d} for d in ("Tue", "Fri")}
    assert by_day["Tue"] == {"V1": "DR2", "V3": "DR1"}
    assert by_day["Fri"] == {"V1": "DR3", "V3": "DR1"}


def test_heavy_item_on_tuesday_goes_on_the_luton_with_seed_drivers():
    result = plan([order("HM-1")], [item("HM-1", width=1800)], vans=SEED_VANS, drivers=SEED_DRIVERS)
    assert result.unplaced == []
    assert find_stop(result, "HM-1")[0].van_id == "V3"


def test_every_van_gets_a_driver_when_there_are_enough():
    drivers = SEED_DRIVERS + [{"driver_id": "DR4", "name": "Kim", "can_drive": "V2", "works_days": "Mon"}]
    result = plan([], [], vans=SEED_VANS, drivers=drivers)
    monday = {vd.van_id: vd.driver_id for vd in result.van_days if vd.day == "Mon"}
    assert monday == {"V1": "DR2", "V2": "DR4", "V3": "DR1"}


def test_later_van_day_already_serving_the_area_beats_an_empty_earlier_one():
    # Heavy order must take Mon V3 (tail-lift). The light one, same area, joins it
    # rather than starting Mon V1, which comes first in day/van order.
    orders = [order("HM-1"), order("HM-2", "GU3 1AA")]
    items = [item("HM-1", width=1800), item("HM-2")]
    result = plan(orders, items, vans=SEED_VANS, drivers=SEED_DRIVERS)
    heavy_day, _ = find_stop(result, "HM-1")
    assert heavy_day.van_id == "V3"
    assert find_stop(result, "HM-2")[0] is heavy_day


def test_unknown_product_is_unplaced_not_zero_kg():
    result = plan([order("HM-1")], [item("HM-1", width=1800, product="Vanty unit")], drivers=TWO_DRIVERS)
    assert result.unplaced == [("HM-1", "unknown product/stone/basin on item 1: 'Vanty unit'")]


def test_unknown_stone_and_basin_are_unplaced():
    result = plan([order("HM-1"), order("HM-2")],
                  [item("HM-1", stone="Marble?"), item("HM-2", basin="Mystery")])
    assert dict(result.unplaced) == {
        "HM-1": "unknown product/stone/basin on item 1: 'Marble?'",
        "HM-2": "unknown product/stone/basin on item 1: 'Mystery'",
    }


def test_days_and_van_ids_are_matched_ignoring_case_and_spaces():
    drivers = [{"driver_id": "DR1", "name": "D", "can_drive": "v1 , V2", "works_days": "mon, TUE"}]
    vans = [dict(VANS[0], van_id=" v1 ")]
    result = plan([order("HM-1")], [item("HM-1")], vans=vans, drivers=drivers)
    assert [(vd.day, vd.van_id) for vd in result.van_days] == [("Mon", "V1"), ("Tue", "V1")]
    moved = move_order(result, "HM-1", "tue", "v1")
    assert find_stop(moved, "HM-1")[0].day == "Tue"


def test_empty_week_gives_empty_van_days_and_nothing_unplaced():
    result = plan([], [])
    assert result.unplaced == [] and all(vd.stops == [] for vd in result.van_days)


def test_order_with_no_items_is_unplaced():
    result = plan([order("HM-1")], [])
    assert result.unplaced == [("HM-1", "no items on order")]


def test_lower_case_unspaced_postcode_is_planned():
    result = plan([order("HM-1", "gu24ab")], [item("HM-1")])
    assert find_stop(result, "HM-1")[1].area == "Guildford"


def test_second_stop_eta_is_first_eta_plus_forty_minutes_plus_travel():
    result = plan([order("HM-1", "GU2 1AA"), order("HM-2", "GU3 1AA")], [item("HM-1"), item("HM-2")])
    first, second = find_stop(result, "HM-1")[0].stops
    leg = haversine_km((51.24, -0.60), (51.25, -0.62)) * 1.3 / 45 * 60
    start = 8 * 60 + haversine_km((51.2362, -0.5704), (51.24, -0.60)) * 1.3 / 45 * 60
    expected = round(start + 40 + leg)
    assert second.eta == f"{expected // 60:02d}:{expected % 60:02d}"
