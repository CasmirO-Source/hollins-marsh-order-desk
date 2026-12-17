"""Rules-based weekly delivery planner.

Why no optimiser: Sam must be able to follow every decision, and the brief asks
for a simple method, not the perfect one. Orders are sorted, then dropped into
the first van-day that fits. The planner only proposes: a person can move
orders around, and nothing reaches the Sheet until `confirm_plan` is called.
"""
import math
from dataclasses import dataclass, field, replace

from orderdesk.rules.catalogue import Catalogue
from orderdesk.seed.reference import WORKSHOP
from orderdesk.store import RowNotFound, Store, StaleWrite

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
PACKAGING_FACTOR = 1.3      # boxes and padding make an item take more room than its size
ROAD_FACTOR = 1.3           # roads are longer than the straight line
SPEED_KMH = 45              # road average
MINUTES_PER_STOP = 40       # unloading and carrying in
START_MINUTES = 8 * 60      # vans leave the workshop at 08:00
TWO_PERSON_KG = 40
TAIL_LIFT_KG = 75           # a single item heavier than this needs a tail-lift van
FULL_FRACTION = 0.9
MAX_BAND_MM = 1800          # widest width in the catalogue; anything wider is bespoke

READY = "Ready for delivery"
BOOKED = "Delivery booked"

BESPOKE_WARNING = "bespoke size: weight estimated"


@dataclass
class Stop:
    order_id: str
    postcode: str
    area: str
    eta: str
    volume: float
    weight: float
    heaviest_item_kg: float
    # Extras so move_order can recompute a van-day without the Sheet rows.
    lat: float = 0.0
    lon: float = 0.0
    bespoke: bool = False


@dataclass
class VanDay:
    day: str
    van_id: str
    driver_id: "str | None"
    stops: list[Stop]
    volume_used: float
    weight_used: float
    warnings: list[str]
    # The van's limits, kept here so warnings can be recomputed after a move.
    capacity_m3: float = 0.0
    payload_kg: float = 0.0
    tail_lift: bool = False


@dataclass
class Plan:
    week: str
    van_days: list[VanDay]
    unplaced: list[tuple[str, str]]
    # Loads of unplaced orders that could still be placed by hand (e.g. "no space").
    unplaced_stops: dict[str, Stop] = field(default_factory=dict)


# ---------------------------------------------------------------- small helpers

def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Straight-line distance in km between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def postcode_district(postcode: str) -> str:
    """The outward code: "GU1 4AB" and "gu14ab" both give "GU1"."""
    text = str(postcode or "").strip().upper()
    if " " in text:
        return text.split()[0]
    return text[:-3] if len(text) > 3 else text


def _is_bespoke(item: dict) -> bool:
    return (item.get("width_mm") or 0) > MAX_BAND_MM


def item_load(item: dict, catalogue: Catalogue) -> tuple[float, float]:
    """(volume in m3, weight in kg) of one item.

    Volume is W x D x H plus 30% for packaging. Weight is the product band plus
    the stone top (its weight is per 1000 mm of width) plus the basin. A blank
    stone or basin (cabinets have none) weighs nothing. Wider than 1800 mm is
    bespoke: we have no band, so the 1800 band stands in for it.
    """
    width, depth, height = item.get("width_mm"), item.get("depth_mm"), item.get("height_mm")
    if not (width and depth and height):
        raise ValueError("item is missing a dimension")
    volume = width * depth * height / 1e9 * PACKAGING_FACTOR

    # An unknown name must not silently weigh 0 kg (it could slip past the tail-lift check).
    band = catalogue.product_band(item.get("product") or "", min(width, MAX_BAND_MM))
    if band is None:
        raise ValueError(f"unknown product: {item.get('product')!r}")
    weight = band.weight_kg
    stone_name = item.get("stone_top") or ""
    if stone_name:  # blank means no stone (cabinets): 0 kg
        stone = catalogue.find("stone", stone_name)
        if stone is None:
            raise ValueError(f"unknown stone: {stone_name!r}")
        weight += stone.weight_kg * width / 1000
    basin_name = item.get("basin") or ""
    if basin_name:
        basin = catalogue.find("basin", basin_name)
        if basin is None:
            raise ValueError(f"unknown basin: {basin_name!r}")
        weight += basin.weight_kg
    return volume, weight


# ---------------------------------------------------------------- van-days

def _eta_text(minutes: float) -> str:
    total = int(round(minutes))
    return f"{total // 60:02d}:{total % 60:02d}"


def _travel_minutes(a: tuple[float, float], b: tuple[float, float]) -> float:
    return haversine_km(a, b) * ROAD_FACTOR / SPEED_KMH * 60


def _warnings(van_day: VanDay) -> list[str]:
    """Everything Sam should look at on this van-day."""
    ordered = van_day.stops
    warnings: list[str] = []
    if any(s.heaviest_item_kg > TWO_PERSON_KG for s in ordered):
        warnings.append("two-person lift")
    if any(s.heaviest_item_kg > TAIL_LIFT_KG for s in ordered) and not van_day.tail_lift:
        warnings.append("needs a tail-lift van")
    if any(s.bespoke for s in ordered):
        warnings.append(BESPOKE_WARNING)
    if van_day.volume_used > van_day.capacity_m3:
        warnings.append("over capacity (volume)")
    if van_day.weight_used > van_day.payload_kg:
        warnings.append("over capacity (payload)")
    if (van_day.volume_used <= van_day.capacity_m3 and van_day.weight_used <= van_day.payload_kg
            and (van_day.volume_used > FULL_FRACTION * van_day.capacity_m3
                 or van_day.weight_used > FULL_FRACTION * van_day.payload_kg)):
        warnings.append("over 90% full")
    return warnings


def _refresh(van_day: VanDay) -> None:
    """Recompute stop order, ETAs, totals and warnings of one van-day.

    Stops go nearest-neighbour from the workshop: always drive to the closest
    stop not yet visited. ETAs cover the outbound trip only.
    """
    remaining = sorted(van_day.stops, key=lambda s: s.order_id)  # order_id breaks ties
    here = (WORKSHOP[1], WORKSHOP[2])
    clock = START_MINUTES
    ordered: list[Stop] = []
    while remaining:
        nearest = min(remaining, key=lambda s: haversine_km(here, (s.lat, s.lon)))
        remaining.remove(nearest)
        clock += _travel_minutes(here, (nearest.lat, nearest.lon))
        ordered.append(replace(nearest, eta=_eta_text(clock)))
        clock += MINUTES_PER_STOP
        here = (nearest.lat, nearest.lon)
    van_day.stops = ordered
    van_day.volume_used = sum(s.volume for s in ordered)
    van_day.weight_used = sum(s.weight for s in ordered)

    van_day.warnings = _warnings(van_day)


def _split_list(text: str) -> list[str]:
    return [part.strip() for part in str(text or "").split(",") if part.strip()]


def _day(text: str) -> str:
    """"mon", " MONDAY" and "Mon" all give "Mon"."""
    return str(text).strip().title()[:3]


def _van_id(text: str) -> str:
    return str(text).strip().upper()


def _build_van_days(vans: list[dict], drivers: list[dict]) -> list[VanDay]:
    """One VanDay per (day, van) that has a driver.

    The tail-lift van is the scarce one, so it gets a driver first; each van then
    takes the driver with the fewest other options, which leaves flexible drivers
    for the vans still to fill. Ties go to the lower driver_id. A driver must work
    that day, be able to drive the van and not already be driving another van.
    """
    def has_lift(van: dict) -> bool:
        return str(van["tail_lift"]).strip().lower() == "yes"

    fill_order = sorted(vans, key=lambda v: (not has_lift(v), _van_id(v["van_id"])))
    van_days: list[VanDay] = []
    for day in DAYS:
        used: set[str] = set()
        todays: list[VanDay] = []
        for van in fill_order:
            options = [d for d in drivers
                       if d["driver_id"] not in used
                       and day in [_day(x) for x in _split_list(d["works_days"])]
                       and _van_id(van["van_id"]) in [_van_id(x) for x in _split_list(d["can_drive"])]]
            if not options:
                continue
            driver = min(options, key=lambda d: (len(_split_list(d["can_drive"])), d["driver_id"]))
            used.add(driver["driver_id"])
            todays.append(VanDay(
                day=day, van_id=_van_id(van["van_id"]), driver_id=driver["driver_id"], stops=[],
                volume_used=0.0, weight_used=0.0, warnings=[],
                capacity_m3=float(van["load_volume_m3"] or 0),
                payload_kg=float(van["max_payload_kg"] or 0),
                tail_lift=has_lift(van),
            ))
        van_days.extend(sorted(todays, key=lambda vd: vd.van_id))  # plan shows vans in van_id order
    return van_days


# ---------------------------------------------------------------- planning

def _build_stop(order: dict, items: list[dict], catalogue: Catalogue,
                coords: dict[str, tuple[float, float, str]]) -> "Stop | str":
    """Turn an order into a Stop, or return the reason it cannot be planned."""
    district = postcode_district(order.get("delivery_postcode", ""))
    if district not in coords:
        return "postcode not in Postcodes tab"
    if not items:
        return "no items on order"
    volume = weight = heaviest = 0.0
    bespoke = False
    for item in sorted(items, key=lambda i: i["item_no"]):
        if not (item.get("width_mm") and item.get("depth_mm") and item.get("height_mm")):
            return f"missing dimensions on item {item['item_no']}"
        try:
            item_volume, item_weight = item_load(item, catalogue)
        except ValueError as problem:  # unknown product, stone or basin name
            name = str(problem).split(": ", 1)[1]
            return f"unknown product/stone/basin on item {item['item_no']}: {name}"
        volume += item_volume
        weight += item_weight
        heaviest = max(heaviest, item_weight)
        bespoke = bespoke or _is_bespoke(item)
    lat, lon, area = coords[district]
    return Stop(order_id=order["order_id"], postcode=order["delivery_postcode"], area=area, eta="",
                volume=volume, weight=weight, heaviest_item_kg=heaviest, lat=lat, lon=lon, bespoke=bespoke)


def _fits(van_day: VanDay, stop: Stop) -> bool:
    if stop.heaviest_item_kg > TAIL_LIFT_KG and not van_day.tail_lift:
        return False
    return (van_day.volume_used + stop.volume <= van_day.capacity_m3
            and van_day.weight_used + stop.weight <= van_day.payload_kg)


def _place(stop: Stop, van_days: list[VanDay]) -> bool:
    """First-fit: try van-days already serving the area, then empty ones.

    Two passes so a later van-day that already has this area beats an earlier
    empty one (keeps one area on one van). Both go in day/van order.
    """
    same_area = [vd for vd in van_days if any(s.area == stop.area for s in vd.stops)]
    empty = [vd for vd in van_days if not vd.stops]
    for van_day in same_area + empty:
        if _fits(van_day, stop):
            van_day.stops.append(stop)
            _refresh(van_day)
            return True
    return False


def plan_week(week: str, orders: list[dict], items: list[dict], customers: list[dict],
              vans: list[dict], drivers: list[dict], postcodes: list[dict],
              catalogue: Catalogue) -> Plan:
    """Propose a delivery plan for one ISO week such as "2027-W01".

    `customers` is accepted to match the brief but not needed: the delivery
    postcode is on the order itself.
    """
    # district -> (lat, lon, area); area distance comes from the area's first district
    coords = {p["district"]: (p["lat"], p["lon"], p["area_name"]) for p in postcodes}
    area_distance: dict[str, float] = {}
    for row in postcodes:
        area_distance.setdefault(row["area_name"], haversine_km((WORKSHOP[1], WORKSHOP[2]), (row["lat"], row["lon"])))

    van_days = _build_van_days(vans, drivers)
    unplaced: list[tuple[str, str]] = []
    unplaced_stops: dict[str, Stop] = {}
    candidates: list[Stop] = []
    for order in orders:
        if order.get("status") != READY or order.get("target_delivery_week") != week:
            continue
        order_items = [i for i in items if i["order_id"] == order["order_id"]]
        built = _build_stop(order, order_items, catalogue, coords)
        if isinstance(built, str):
            unplaced.append((order["order_id"], built))
        else:
            candidates.append(built)

    # Nearest area first, then biggest first: big orders get the first pick of space.
    candidates.sort(key=lambda s: (area_distance[s.area], -s.volume, s.order_id))
    for stop in candidates:
        if _place(stop, van_days):
            continue
        any_tail_lift = any(vd.tail_lift for vd in van_days)
        if stop.heaviest_item_kg > TAIL_LIFT_KG and not any_tail_lift:
            reason = "too heavy for any van without tail-lift"
        else:
            reason = "no space left this week"
        unplaced.append((stop.order_id, reason))
        unplaced_stops[stop.order_id] = stop
    return Plan(week=week, van_days=van_days, unplaced=unplaced, unplaced_stops=unplaced_stops)


def move_order(plan: Plan, order_id: str, day: str, van_id: str) -> Plan:
    """Return a new plan with the order moved to another day and van.

    Going over capacity is only a warning: Sam may know the load will fit.
    """
    new = Plan(
        week=plan.week,
        van_days=[replace(vd, stops=list(vd.stops), warnings=list(vd.warnings)) for vd in plan.van_days],
        unplaced=list(plan.unplaced),
        unplaced_stops=dict(plan.unplaced_stops),
    )
    day, van_id = _day(day), _van_id(van_id)
    target = next((vd for vd in new.van_days if vd.day == day and vd.van_id == van_id), None)
    if target is None:
        raise ValueError(f"no van {van_id} with a driver on {day}")

    stop = None
    for van_day in new.van_days:
        for candidate in van_day.stops:
            if candidate.order_id == order_id:
                stop = candidate
                van_day.stops = [s for s in van_day.stops if s.order_id != order_id]
                _refresh(van_day)
    if stop is None and order_id in new.unplaced_stops:
        stop = new.unplaced_stops.pop(order_id)
        new.unplaced = [(o, r) for o, r in new.unplaced if o != order_id]
    if stop is None:
        raise ValueError(f"order {order_id} is not in the plan or cannot be placed by hand")

    target.stops.append(stop)
    _refresh(target)
    return new


def confirm_plan(store: Store, plan: Plan) -> list[str]:
    """Write the plan to the Sheet and book each placed order.

    Returns the order ids that were skipped: deleted from the Sheet, or no longer
    "Ready for delivery" (someone changed them since the plan was made). Orders
    are read once and checked before any write, so a missing order can't leave
    the plan half-booked. The week's rows are added with append, so other weeks
    are never rewritten; a week that already has rows is refused with ValueError
    (a person clears it in the Sheet first).
    """
    if any(row["plan_week"] == plan.week for row in store.read("Deliveries")):
        raise ValueError(f"{plan.week} already has deliveries in the Sheet")
    statuses = {row["order_id"]: row["status"] for row in store.read("Orders")}
    planned = [stop.order_id for van_day in plan.van_days for stop in van_day.stops]
    skipped = [order_id for order_id in planned if statuses.get(order_id) != READY]

    rows: list[dict] = []
    for van_day in plan.van_days:
        stop_no = 0
        for stop in van_day.stops:
            if stop.order_id in skipped:
                continue
            try:
                store.update("Orders", {"order_id": stop.order_id}, {"status": BOOKED},
                             expect={"status": READY})
            except (StaleWrite, RowNotFound):  # changed or deleted in the moment since we read it
                skipped.append(stop.order_id)
                continue
            stop_no += 1
            rows.append({"plan_week": plan.week, "day": van_day.day, "van_id": van_day.van_id,
                         "driver_id": van_day.driver_id or "", "stop_no": stop_no,
                         "order_id": stop.order_id, "postcode": stop.postcode,
                         "est_arrival": stop.eta, "state": "confirmed"})
    store.append("Deliveries", rows)
    return skipped
