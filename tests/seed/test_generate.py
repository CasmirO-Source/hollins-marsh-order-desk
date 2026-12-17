"""The seed data: deterministic, internally consistent and priced by the real rules."""
import json
import random
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.pricing import build_quote
from orderdesk.rules.spec import check_value, missing_fields, quote_in_message
from orderdesk.schema import FIELD_CATEGORY, ITEM_FIELDS, STATUSES, TABS
from orderdesk.seed.generate import LIVE_INBOX_PATH, MISMATCHED_QUOTE_ORDERS, build_seed
from orderdesk.seed.cast import CAST_ORDERS
from orderdesk.seed.messages import CHATTER_DONE, CHATTER_INVOICE, CHATTER_MAKING, CHATTER_PAID, milestones
from orderdesk.seed.reference import DRIVERS, PARTNERS, POSTCODES, VANS, WORKSHOP

QUOTED_INDEX = STATUSES.index("Quoted")


@pytest.fixture(scope="module")
def seed() -> dict:
    return build_seed(random.Random(42))


@pytest.fixture(scope="module")
def catalogue(seed) -> Catalogue:
    return Catalogue.from_rows(seed["Catalogue"])


def items_of(seed: dict, order_id: str) -> list[dict]:
    return [item for item in seed["OrderItems"] if item["order_id"] == order_id]


def adjustments_of(seed: dict, order_id: str) -> list[dict]:
    return [row for row in seed["OrderAdjustments"] if row["order_id"] == order_id]


def quoted_orders(seed: dict) -> list[dict]:
    return [order for order in seed["Orders"] if STATUSES.index(order["status"]) >= QUOTED_INDEX]


def district(postcode: str) -> str:
    return postcode.split()[0].upper()


def test_seed_is_deterministic():
    assert build_seed(random.Random(42)) == build_seed(random.Random(42))


def test_every_tab_present_with_schema_columns(seed):
    assert set(seed) == set(TABS)
    for tab, rows in seed.items():
        for row in rows:
            assert list(row) == TABS[tab], tab


def test_sizes_are_roughly_as_planned(seed):
    assert 55 <= len(seed["Customers"]) <= 65
    assert 75 <= len(seed["Orders"]) <= 85
    assert len(seed["Partners"]) == 6
    assert 200 <= len(seed["Inbox"]) - 30 <= 260
    for order in seed["Orders"]:
        assert 1 <= len(items_of(seed, order["order_id"])) <= 4


def test_reference_data():
    assert len(PARTNERS) == 6
    assert all(0.05 <= p["commission_rate"] <= 0.12 for p in PARTNERS)
    assert [v["van_id"] for v in VANS] == ["V1", "V2", "V3"]
    assert [v["tail_lift"] for v in VANS] == ["no", "no", "yes"]
    assert [d["driver_id"] for d in DRIVERS] == ["DR1", "DR2", "DR3"]
    assert DRIVERS[2]["name"] == "Sam" and DRIVERS[2]["works_days"] == "Fri"
    assert 35 <= len(POSTCODES) <= 45
    assert WORKSHOP == ("GU1", 51.2362, -0.5704)


def test_ids_follow_the_house_format(seed):
    assert [o["order_id"] for o in seed["Orders"]][:20] == [f"HM-{n}" for n in range(1001, 1021)]
    assert all(re.fullmatch(r"C-\d{4}", c["customer_id"]) for c in seed["Customers"])
    assert all(re.fullmatch(r"M-\d{5}", m["message_id"]) for m in seed["Inbox"])
    assert all(re.fullmatch(r"SC-\d{5}", s["change_id"]) for s in seed["SpecChanges"])
    assert all(re.fullmatch(r"INV-2026-\d{4}", i["invoice_no"]) for i in seed["Invoices"])
    for tab, column in [("Orders", "order_id"), ("Customers", "customer_id"), ("Inbox", "message_id")]:
        ids = [row[column] for row in seed[tab]]
        assert len(ids) == len(set(ids)), tab


def test_every_reference_resolves(seed):
    customers = {c["customer_id"] for c in seed["Customers"]}
    orders = {o["order_id"] for o in seed["Orders"]}
    partners = {p["partner_id"] for p in seed["Partners"]}
    messages = {m["message_id"] for m in seed["Inbox"]}
    for order in seed["Orders"]:
        assert order["customer_id"] in customers
        assert order["partner_id"] in partners | {""}
    for customer in seed["Customers"]:
        assert customer["partner_id"] in partners | {""}
    for tab in ["OrderItems", "SpecChanges", "Invoices", "OrderAdjustments"]:
        for row in seed[tab]:
            assert row["order_id"] in orders, tab
    for message in seed["Inbox"]:
        assert message["matched_order_id"] in orders | {""}
    for change in seed["SpecChanges"]:
        assert change["source_message_id"] in messages


def test_at_least_one_order_per_status(seed):
    assert {order["status"] for order in seed["Orders"]} == set(STATUSES)


def test_items_complete_from_quoted_onwards(seed):
    for order in quoted_orders(seed):
        for item in items_of(seed, order["order_id"]):
            assert missing_fields(item) == [], order["order_id"]


def test_some_early_items_still_have_gaps(seed):
    early = [o for o in seed["Orders"] if STATUSES.index(o["status"]) < QUOTED_INDEX]
    gaps = [i for o in early for i in items_of(seed, o["order_id"]) if missing_fields(i)]
    assert len(gaps) >= 10


def test_every_item_value_passes_the_catalogue_check(seed, catalogue):
    for item in seed["OrderItems"]:
        for field in ITEM_FIELDS:
            value = item[field]
            if value in ("", None):
                continue
            result = check_value(catalogue, field, str(value))
            assert result.status == "ok", (item["order_id"], field, value)
            if field in FIELD_CATEGORY:
                assert result.value == value  # stored under the catalogue's own spelling


def test_quotes_match_the_pricing_rules_except_two(seed, catalogue):
    mismatched = []
    for order in quoted_orders(seed):
        quote = build_quote(order, items_of(seed, order["order_id"]), adjustments_of(seed, order["order_id"]), catalogue)
        sheet_total = Decimal(str(order["quote_total_inc_vat"]))
        if sheet_total != quote.total:
            mismatched.append(order["order_id"])
            assert sheet_total - quote.total == Decimal("40.00")
            assert order["status"] == "Delivered"
    assert tuple(sorted(mismatched)) == tuple(sorted(MISMATCHED_QUOTE_ORDERS))
    assert len(MISMATCHED_QUOTE_ORDERS) == 2


def test_no_quote_before_quoted(seed):
    for order in seed["Orders"]:
        if STATUSES.index(order["status"]) < QUOTED_INDEX:
            assert order["quote_total_inc_vat"] in ("", None)


def test_deposits_are_half_the_quote(seed):
    paid_index = STATUSES.index("Deposit paid")
    for order in quoted_orders(seed):
        total = Decimal(str(order["quote_total_inc_vat"]))
        if STATUSES.index(order["status"]) >= paid_index:
            assert abs(Decimal(str(order["deposit_paid"])) * 2 - total) <= Decimal("0.01")


def test_ready_for_delivery_week_is_plannable(seed, catalogue):
    ready = [o for o in seed["Orders"] if o["status"] == "Ready for delivery"]
    assert 10 <= len(ready) <= 14
    areas = {p["district"]: p["area_name"] for p in POSTCODES}
    assert all(o["target_delivery_week"] == "2027-W01" for o in ready)
    assert all(district(o["delivery_postcode"]) in areas for o in ready)
    assert 3 <= len({areas[district(o["delivery_postcode"])] for o in ready}) <= 5
    heavy = []
    for order in ready:
        for item in items_of(seed, order["order_id"]):
            band = catalogue.product_band(item["product"], item["width_mm"])
            stone = catalogue.find("stone", item["stone_top"])  # None for a cabinet with no basin
            basin = catalogue.find("basin", item["basin"])
            weight = band.weight_kg
            weight += stone.weight_kg * item["width_mm"] / 1000 if stone else 0
            weight += basin.weight_kg if basin else 0
            if weight > 75:
                heavy.append(order["order_id"])
    assert heavy, "at least one ready order needs the tail-lift van"


def test_item_dimensions_are_realistic(seed):
    for item in seed["OrderItems"]:
        if item["product"] == "Vanity unit" and item["width_mm"]:
            assert 500 <= item["width_mm"] <= 1800
        if item["product"] == "Vanity unit" and item["depth_mm"]:
            assert 350 <= item["depth_mm"] <= 550
        if item["product"] == "Vanity unit" and item["height_mm"]:
            assert 450 <= item["height_mm"] <= 900
        if item["product"] == "Tall cabinet" and item["height_mm"]:
            assert 1600 <= item["height_mm"] <= 2000


def test_invoices_cover_invoiced_and_paid_orders(seed, catalogue):
    billed = [o for o in seed["Orders"] if o["status"] in ("Invoiced", "Paid")]
    assert len(billed) >= 15
    invoices = {i["order_id"]: i for i in seed["Invoices"]}
    assert set(invoices) == {o["order_id"] for o in billed}
    for order in billed:
        invoice = invoices[order["order_id"]]
        quote = build_quote(order, items_of(seed, order["order_id"]), adjustments_of(seed, order["order_id"]), catalogue)
        assert Decimal(str(invoice["net"])) == quote.net
        assert Decimal(str(invoice["vat"])) == quote.vat
        assert Decimal(str(invoice["total"])) == quote.total
        assert Decimal(str(invoice["deposit_applied"])) == Decimal(str(order["deposit_paid"]))
        assert Decimal(str(invoice["balance_due"])) == quote.total - Decimal(str(order["deposit_paid"]))
        if order["status"] == "Paid":
            assert invoice["paid"] == "yes" and "2026-10-01" <= invoice["paid_date"] <= "2026-12-15"
        else:
            assert invoice["paid"] == "no" and invoice["paid_date"] == ""
    paid_months = {i["paid_date"][:7] for i in seed["Invoices"] if i["paid"] == "yes"}
    assert paid_months == {"2026-10", "2026-11", "2026-12"}
    referred = [o for o in billed if o["partner_id"]]
    assert len(billed) / 4 <= len(referred) <= len(billed) / 2


def test_partner_commission_has_paid_work_in_november(seed):
    referred = {o["order_id"] for o in seed["Orders"] if o["partner_id"]}
    november = [i for i in seed["Invoices"] if i["order_id"] in referred and i["paid_date"].startswith("2026-11")]
    assert november


def test_exactly_thirty_unprocessed_messages_from_the_live_inbox(seed):
    live = [m for m in seed["Inbox"] if m["processed"] == "no"]
    assert len(live) == 30
    assert all(m["matched_order_id"] == "" for m in live)
    assert all("2026-12-16 07:30" <= m["received_at"] <= "2026-12-16 16:00" for m in live)
    fixture = [json.loads(line) for line in Path(LIVE_INBOX_PATH).read_text().splitlines() if line.strip()]
    assert [m["message_id"] for m in live] == [m["message_id"] for m in fixture]
    historic_ids = [int(m["message_id"][2:]) for m in seed["Inbox"] if m["processed"] == "yes"]
    assert [int(m["message_id"][2:]) for m in live] == list(range(max(historic_ids) + 1, max(historic_ids) + 31))


def test_historic_messages_are_processed_and_in_the_past(seed):
    historic = [m for m in seed["Inbox"] if m["processed"] == "yes"]
    assert all(m["matched_order_id"] for m in historic)
    assert all(m["received_at"] < "2026-12-16" for m in historic)
    assert {m["channel"] for m in historic} == {"email", "whatsapp", "instagram", "phone_note"}


def test_spec_changes_quote_their_source_message(seed):
    bodies = {m["message_id"]: m["body"] for m in seed["Inbox"]}
    assert seed["SpecChanges"]
    for change in seed["SpecChanges"]:
        assert quote_in_message(change["quote"], bodies[change["source_message_id"]]), change
        assert change["approved_by"] in {"Priya", "Tom", "Ellie", "Sam"}
        assert change["order_id"] in {f"HM-{n}" for n in range(1001, 1021)}


def test_spec_changes_explain_every_confirmed_cast_field(seed):
    changes = {(c["order_id"], c["item_no"], c["field"]): c["new_value"] for c in seed["SpecChanges"]}
    for item in seed["OrderItems"]:
        if int(item["order_id"][3:]) > 1020:
            continue
        for field in ITEM_FIELDS:
            if item[field] not in ("", None):
                assert changes[(item["order_id"], item["item_no"], field)] == str(item[field])


def test_sender_formats(seed):
    for message in seed["Inbox"]:
        sender, channel = message["sender"], message["channel"]
        if channel == "email":
            assert re.fullmatch(r"[^@\s]+@[\w.-]+\.\w+", sender), sender
        elif channel in ("whatsapp", "phone_note"):
            assert re.fullmatch(r"\+44 7700 900\d{3}", sender), sender
        else:
            assert sender.startswith("@"), sender


def test_personal_data_is_obviously_fictional(seed):
    # Business addresses may use a subdomain (clara@studiofenwick.example.co.uk); the domain is always example.*.
    fictional = re.compile(r"[^@\s]+@([\w-]+\.)*example\.(com|co\.uk)")
    emails = [c["email"] for c in seed["Customers"]] + [p["email"] for p in seed["Partners"]]
    emails += [m["sender"] for m in seed["Inbox"] if m["channel"] == "email"]
    for email in emails:
        assert email == "" or fictional.fullmatch(email), email
    for customer in seed["Customers"]:
        for column in ("phone", "whatsapp"):
            digits = re.sub(r"\D", "", customer[column])
            assert digits == "" or re.fullmatch(r"(44|0)7700900\d{3}", digits), customer[column]


def test_live_inbox_refers_only_to_seeded_orders(seed):
    orders = {o["order_id"] for o in seed["Orders"]}
    live = [m for m in seed["Inbox"] if m["processed"] == "no"]
    for message in live:
        for mentioned in re.findall(r"HM-\d{4}", message["body"] + message["subject"]):
            assert mentioned in orders


def test_empty_tabs_until_the_app_writes_them(seed):
    for tab in ["Suggestions", "Drafts", "Deliveries"]:
        assert seed[tab] == []


def test_cabinets_without_basins_are_complete_from_quoted_onwards(seed):
    cabinets = [i for o in quoted_orders(seed) for i in items_of(seed, o["order_id"]) if i["product"] != "Vanity unit"]
    assert cabinets, "some quoted orders include a tall, wall or mirror cabinet"
    for item in cabinets:
        assert [item[f] for f in ("stone_top", "basin", "taps", "waste")] == ["", "", "", ""]
        assert item["paint_colour"]


# --- Historic timelines keep events in order ---------------------------------

def _messages_by_order(seed: dict) -> dict[str, list[dict]]:
    threads: dict[str, list[dict]] = {}
    for message in seed["Inbox"]:
        if message["processed"] == "yes":
            threads.setdefault(message["matched_order_id"], []).append(message)
    return threads


def _week_monday(week: str) -> str:
    year, number = week.split("-W")
    return date.fromisocalendar(int(year), int(number), 1).isoformat()


def test_no_thanks_for_delivery_before_the_delivery_week(seed):
    weeks = {o["order_id"]: o["target_delivery_week"] for o in seed["Orders"]}
    for order_id, thread in _messages_by_order(seed).items():
        for message in thread:
            if any(line in message["body"] for line in CHATTER_DONE):
                assert weeks[order_id], order_id
                assert message["received_at"] >= _week_monday(weeks[order_id]), (order_id, message["message_id"])


def test_no_deposit_or_progress_chat_before_the_last_spec_change(seed):
    last_change = {}
    for change in seed["SpecChanges"]:
        last_change[change["order_id"]] = max(last_change.get(change["order_id"], ""), change["approved_at"])
    later_lines = [line.split(",")[0] for line in CHATTER_PAID] + CHATTER_MAKING
    for order_id, thread in _messages_by_order(seed).items():
        for message in thread:
            if order_id in last_change and any(line in message["body"] for line in later_lines):
                assert message["received_at"] > last_change[order_id], (order_id, message["message_id"])


def test_invoice_chat_comes_after_the_invoice(seed):
    issued = {i["order_id"]: i["issued"] for i in seed["Invoices"]}
    for order_id, thread in _messages_by_order(seed).items():
        for message in thread:
            if any(line in message["body"] for line in CHATTER_INVOICE):
                assert message["received_at"] >= issued[order_id], (order_id, message["message_id"])


def test_every_spec_change_is_approved_before_the_quote(seed):
    quoted = {o["order_id"]: milestones(o)["quoted"] for o in CAST_ORDERS}
    for change in seed["SpecChanges"]:
        if quoted[change["order_id"]]:
            assert change["approved_at"] < quoted[change["order_id"]].isoformat(), change


def test_cast_milestones_run_in_order():
    for order in CAST_ORDERS:
        dates = [d for d in milestones(order).values() if d]
        assert dates == sorted(dates), (order["order_id"], milestones(order))
