"""Build the whole demo Sheet: every tab, as lists of rows.

Where each part comes from:
- the cast (`cast.py`): 15 customers and 20 orders written by hand, because
  the live inbox talks about them;
- the filler (`filler.py`): 45 more customers and 60 more orders, random but
  seeded, for volume;
- prices: worked out by the real pricing rules (`build_quote`), so seeded
  quotes and invoices agree with the app to the penny (except the two orders
  that are wrong on purpose, see MISMATCHED_QUOTE_ORDERS);
- history (`messages.py`): processed messages and the spec changes they justify;
- the live inbox (`data/fixtures/live_inbox.jsonl`): 30 hand-written,
  unprocessed messages for the demo.
"""
import json
import random
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.pricing import Quote, build_quote
from orderdesk.schema import STATUSES, TABS
from orderdesk.seed.cast import CAST_ADJUSTMENTS, CAST_CUSTOMERS, CAST_ORDERS, MISMATCHED_QUOTE_ORDERS
from orderdesk.seed.catalogue import CATALOGUE_ROWS
from orderdesk.seed.filler import build_filler
from orderdesk.seed.messages import cast_thread, filler_thread
from orderdesk.seed.reference import DRIVERS, PARTNERS, POSTCODES, VANS

__all__ = ["build_seed", "LIVE_INBOX_PATH", "MISMATCHED_QUOTE_ORDERS"]

LIVE_INBOX_PATH = Path(__file__).resolve().parents[2] / "data" / "fixtures" / "live_inbox.jsonl"
MISMATCH_AMOUNT = Decimal("40.00")
PENNY = Decimal("0.01")


def row(tab: str, values: dict) -> dict:
    """Exactly the tab's columns, in order; anything else (helper keys) is dropped."""
    return {column: values.get(column, "") for column in TABS[tab]}


def money(amount: Decimal) -> float:
    """Pounds as a 2-decimal number for the Sheet."""
    return float(amount.quantize(PENNY, rounding=ROUND_HALF_UP))


def is_quoted(order: dict) -> bool:
    return STATUSES.index(order["status"]) >= STATUSES.index("Quoted")


def number_items(orders: list[dict]) -> list[dict]:
    """OrderItems rows, numbering each order's items 1, 2, 3..."""
    items = []
    for order in orders:
        for number, item in enumerate(order["items"], start=1):
            item.update({"order_id": order["order_id"], "item_no": number})
            items.append(item)
    return items


def quote_for(order: dict, items: list[dict], adjustments: list[dict], catalogue: Catalogue) -> Quote:
    own_items = [item for item in items if item["order_id"] == order["order_id"]]
    own_adjustments = [a for a in adjustments if a["order_id"] == order["order_id"]]
    return build_quote(order, own_items, own_adjustments, catalogue)


def price_orders(orders: list[dict], quotes: dict[str, Quote]) -> None:
    """Fill quote_total_inc_vat and a 50% deposit, as the app would have.

    The two MISMATCHED_QUOTE_ORDERS get £40 added, as if someone typed over
    the total in the Sheet, so the invoice check has something to catch.
    """
    for order in orders:
        order["quote_total_inc_vat"] = ""
        order["deposit_paid"] = ""
        if order["order_id"] not in quotes:
            continue
        total = quotes[order["order_id"]].total
        if order["order_id"] in MISMATCHED_QUOTE_ORDERS:
            total += MISMATCH_AMOUNT
        order["quote_total_inc_vat"] = money(total)
        if STATUSES.index(order["status"]) >= STATUSES.index("Deposit paid"):
            order["deposit_paid"] = money(total / 2)


def build_invoices(orders: list[dict], quotes: dict[str, Quote]) -> list[dict]:
    """One invoice per Invoiced/Paid order, numbered in the order they were issued."""
    billed = sorted((o for o in orders if o["status"] in ("Invoiced", "Paid")), key=lambda o: o["invoice"]["issued"])
    invoices = []
    for number, order in enumerate(billed, start=1):
        quote = quotes[order["order_id"]]
        deposit = Decimal(str(order["deposit_paid"]))
        paid = order["status"] == "Paid"
        invoices.append({
            "invoice_no": f"INV-2026-{number:04d}", "order_id": order["order_id"], "issued": order["invoice"]["issued"],
            "net": money(quote.net), "vat": money(quote.vat), "total": money(quote.total),
            "deposit_applied": money(deposit), "balance_due": money(quote.total - deposit),
            "paid": "yes" if paid else "no", "paid_date": order["invoice"]["paid_date"] if paid else "",
        })
    return invoices


def build_history(rng: random.Random, customers: list[dict], orders: list[dict], items: list[dict],
                  cast_ids: set[str]) -> tuple[list[dict], list[dict]]:
    """Historic messages (numbered M-00001... oldest first) and SpecChanges citing them."""
    by_id = {customer["customer_id"]: customer for customer in customers}
    messages, changes = [], []
    for order in orders:
        own_items = [item for item in items if item["order_id"] == order["order_id"]]
        customer = by_id[order["customer_id"]]
        if order["order_id"] in cast_ids:
            thread, thread_changes = cast_thread(rng, order, own_items, customer)
            for change in thread_changes:
                change["message"] = thread[change.pop("message_ref")]
            changes += thread_changes
        else:
            thread = filler_thread(rng, order, own_items, customer)
        messages += thread
    messages.sort(key=lambda m: m["received_at"])  # stable, so a thread keeps its order on ties
    for number, message in enumerate(messages, start=1):
        message["message_id"] = f"M-{number:05d}"
    changes.sort(key=lambda c: (c["approved_at"], c["message"]["message_id"]))
    for number, change in enumerate(changes, start=1):
        change["change_id"] = f"SC-{number:05d}"
        change["source_message_id"] = change.pop("message")["message_id"]
    return messages, changes


def load_live_inbox(path: Path = LIVE_INBOX_PATH) -> list[dict]:
    """The 30 hand-written messages, unprocessed. The `about` note is for people, not the Sheet."""
    lines = path.read_text(encoding="utf-8").splitlines()
    messages = [json.loads(line) for line in lines if line.strip()]
    return [{**m, "processed": "no", "matched_order_id": "", "note": ""} for m in messages]


def build_seed(rng: random.Random) -> dict[str, list[dict]]:
    """Every tab of the demo Sheet. Same `rng` seed in, same Sheet out."""
    catalogue = Catalogue.from_rows(CATALOGUE_ROWS)
    cast_orders = [dict(order, items=[dict(item) for item in order["items"]]) for order in CAST_ORDERS]
    filler_customers, filler_orders = build_filler(rng)
    customers = [dict(customer) for customer in CAST_CUSTOMERS] + filler_customers
    orders = cast_orders + filler_orders
    items = number_items(orders)
    adjustments = [dict(adjustment) for adjustment in CAST_ADJUSTMENTS]
    quotes = {o["order_id"]: quote_for(o, items, adjustments, catalogue) for o in orders if is_quoted(o)}
    price_orders(orders, quotes)
    cast_ids = {order["order_id"] for order in CAST_ORDERS}
    history, changes = build_history(rng, customers, orders, items, cast_ids)
    live = load_live_inbox()
    tabs = {
        "Orders": orders, "OrderItems": items, "SpecChanges": changes, "Customers": customers,
        "Inbox": history + live, "Suggestions": [], "Drafts": [], "Catalogue": CATALOGUE_ROWS,
        "OrderAdjustments": adjustments, "Partners": PARTNERS, "Invoices": build_invoices(orders, quotes),
        "Vans": VANS, "Drivers": DRIVERS, "Deliveries": [], "Postcodes": POSTCODES,
    }
    return {tab: [row(tab, values) for values in tabs[tab]] for tab in TABS}
