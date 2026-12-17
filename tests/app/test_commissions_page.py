"""Commissions: what each trade partner earned in a month, from paid invoices only."""

import csv
import io
from datetime import date
from decimal import Decimal

from back_office import month_label, months_up_to, rate_text, statement_csv
from orderdesk.rules.commissions import commission_statement

COMMISSIONS_PAGE = "pages/4_Commissions.py"

PARTNER = {"partner_id": "P-05", "name": "Greywell Homes", "commission_rate": 0.06}
ORDERS = [{"order_id": "HM-1025", "partner_id": "P-05"}, {"order_id": "HM-1026", "partner_id": ""}]
INVOICES = [
    {"invoice_no": "INV-2026-0006", "order_id": "HM-1025", "net": 3638.0, "paid": "yes", "paid_date": "2026-11-06"},
    {"invoice_no": "INV-2026-0007", "order_id": "HM-1026", "net": 4025.0, "paid": "yes", "paid_date": "2026-11-12"},
]


def open_commissions(store, open_page):
    return open_page(store, COMMISSIONS_PAGE).run()


# --- Small helpers, tested directly ---------------------------------------------------------

def test_months_run_from_october_2026_to_this_month_newest_first():
    assert months_up_to(date(2026, 12, 16)) == ["2026-12", "2026-11", "2026-10"]
    assert months_up_to(date(2027, 2, 1)) == ["2027-02", "2027-01", "2026-12", "2026-11", "2026-10"]


def test_month_label_is_the_month_name_and_year():
    assert month_label("2026-11") == "November 2026"


def test_rate_is_shown_as_a_percentage():
    assert rate_text(0.1) == "10%"
    assert rate_text(Decimal("0.06")) == "6%"
    assert rate_text(0.125) == "12.5%"


def test_statement_csv_has_a_line_per_paid_invoice_and_a_total():
    statement = commission_statement(PARTNER, ORDERS, INVOICES, "2026-11")

    rows = list(csv.reader(io.StringIO(statement_csv(PARTNER, statement))))

    assert rows[0] == ["Partner", "Month", "Order", "Invoice", "Paid on", "Net", "Rate", "Commission"]
    assert rows[1] == ["Greywell Homes", "2026-11", "HM-1025", "INV-2026-0006", "2026-11-06", "3638.00", "6%", "218.28"]
    assert rows[-1] == ["Greywell Homes", "2026-11", "Total", "", "", "3638.00", "", "218.28"]
    assert len(rows) == 3  # the other partner's invoice is not on this statement


# --- The page --------------------------------------------------------------------------------

def test_page_defaults_to_this_month_and_lists_months_from_october_2026(seeded_store, open_page):
    app = open_commissions(seeded_store, open_page)

    assert not app.exception
    month = app.selectbox(key="month")
    assert month.value == "2026-12"
    assert month.options == ["December 2026", "November 2026", "October 2026"]


def test_november_2026_shows_a_non_zero_total(seeded_store, open_page):
    before = seeded_store.read("Invoices")
    app = open_commissions(seeded_store, open_page)

    app.selectbox(key="month").select("2026-11").run()

    assert not app.exception
    total = app.metric[0].value
    assert total != "£0.00"
    assert total == "£218.28"  # Greywell Homes: 6% of £3,638.00 paid on 6 November
    table = app.dataframe[0].value
    greywell = table[table["Partner"] == "Greywell Homes"].iloc[0]
    assert (greywell["Paid invoices"], greywell["Net paid"], greywell["Rate"], greywell["Commission"]) == \
        (1, "£3,638.00", "6%", "£218.28")
    assert [button.label for button in app.download_button].count("Download statement (CSV)") == 6
    assert seeded_store.read("Invoices") == before  # a statement never writes


def test_a_hand_typed_rate_gives_a_warning_not_a_crash(make_store, open_page):
    store = make_store(
        Partners=[{"partner_id": "P-01", "name": "Studio Fenwick Interiors", "commission_rate": "10 percent"},
                  PARTNER],
        Orders=ORDERS + [{"order_id": "HM-1027", "partner_id": "P-01"}],
        Invoices=INVOICES + [{"invoice_no": "INV-2026-0008", "order_id": "HM-1027", "net": 100,
                              "paid": "yes", "paid_date": "2026-12-01"}],
    )

    app = open_commissions(store, open_page)
    app.selectbox(key="month").select("2026-11").run()

    assert not app.exception
    assert "P-01" in app.warning[0].value
    assert app.metric[0].value == "£218.28"  # the other partner still adds up


def test_a_partner_name_is_shown_as_typed_not_as_markdown(make_store, open_page):
    store = make_store(Partners=[{**PARTNER, "name": "**Greywell** [Homes](http://x)"}], Orders=ORDERS,
                       Invoices=INVOICES)

    app = open_commissions(store, open_page)

    assert not app.exception
    assert app.expander[0].label.startswith("\\*\\*Greywell\\*\\* \\[Homes\\]")


def test_page_with_an_empty_sheet_shows_an_empty_state(empty_store, open_page):
    app = open_commissions(empty_store, open_page)

    assert not app.exception
    assert "No partners in the Sheet yet." in [element.value for element in app.info]
