from decimal import Decimal

from orderdesk.rules.commissions import commission_statement

PARTNER = {"partner_id": "P-01", "commission_rate": 0.08}
ORDERS = [
    {"order_id": "HM-1001", "partner_id": "P-01"},
    {"order_id": "HM-1002", "partner_id": "P-02"},
    {"order_id": "HM-1003", "partner_id": "P-01"},
]


def invoice(no, order_id, net, paid="yes", paid_date="2026-11-14"):
    return {"invoice_no": no, "order_id": order_id, "net": net, "paid": paid, "paid_date": paid_date}


def test_paid_invoice_earns_commission_in_its_month_only():
    invoices = [invoice("INV-2026-0001", "HM-1001", 2000.00)]
    november = commission_statement(PARTNER, ORDERS, invoices, "2026-11")
    assert november.total == Decimal("160.00")
    assert november.lines == [{"order_id": "HM-1001", "invoice_no": "INV-2026-0001",
                               "paid_date": "2026-11-14", "net": Decimal("2000.0"),
                               "rate": Decimal("0.08"), "commission": Decimal("160.00")}]
    december = commission_statement(PARTNER, ORDERS, invoices, "2026-12")
    assert december.lines == []
    assert december.total == Decimal("0.00")


def test_unpaid_invoice_excluded():
    invoices = [invoice("INV-2026-0001", "HM-1001", 2000.00, paid="no", paid_date="")]
    assert commission_statement(PARTNER, ORDERS, invoices, "2026-11").lines == []


def test_other_partners_orders_excluded():
    invoices = [invoice("INV-2026-0002", "HM-1002", 5000.00)]
    assert commission_statement(PARTNER, ORDERS, invoices, "2026-11").lines == []


def test_commission_rounds_half_up_and_total_sums_lines():
    invoices = [invoice("INV-1", "HM-1001", 100.25), invoice("INV-2", "HM-1003", 100.25)]
    statement = commission_statement(PARTNER, ORDERS, invoices, "2026-11")
    assert statement.total == Decimal("16.04")
    half = commission_statement({"partner_id": "P-01", "commission_rate": 0.05}, ORDERS,
                                [invoice("INV-3", "HM-1001", 0.10)], "2026-11")
    assert half.lines[0]["commission"] == Decimal("0.01")  # 0.005 rounds up


def test_statement_identifies_partner_and_month():
    statement = commission_statement(PARTNER, ORDERS, [], "2026-11")
    assert (statement.partner_id, statement.month) == ("P-01", "2026-11")
    assert statement.total == Decimal("0.00")
