"""Partner commission statements.

Why: partners are paid on money actually received, so only paid invoices count,
in the month they were paid. The sums are fixed rules, never AI.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal


@dataclass
class Statement:
    partner_id: str
    month: str  # "YYYY-MM"
    lines: "list[dict]" = field(default_factory=list)
    total: Decimal = Decimal("0.00")


def commission_statement(partner: dict, orders: "list[dict]", invoices: "list[dict]", month: str) -> Statement:
    """Commission on this partner's invoices paid in `month` (an ISO "YYYY-MM")."""
    partner_id = partner["partner_id"]
    rate = Decimal(str(partner["commission_rate"]))
    own_orders = {order["order_id"] for order in orders if order.get("partner_id") == partner_id}
    lines = []
    for invoice in invoices:
        paid_in_month = str(invoice.get("paid_date") or "")[:7] == month
        if invoice.get("paid") == "yes" and paid_in_month and invoice["order_id"] in own_orders:
            net = Decimal(str(invoice["net"]))
            lines.append({
                "order_id": invoice["order_id"],
                "invoice_no": invoice["invoice_no"],
                "paid_date": invoice["paid_date"],
                "net": net,
                "rate": rate,
                "commission": (net * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            })
    total = sum((line["commission"] for line in lines), Decimal("0.00"))
    return Statement(partner_id, month, lines, total)
