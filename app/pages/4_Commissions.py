"""Commissions: what each trade partner has earned in a month.

Partners are paid on money actually received, so only invoices paid in the
chosen month count. The sums are fixed rules (orderdesk/rules/commissions.py),
never AI. This page only reads the Sheet.
"""

from decimal import Decimal, InvalidOperation

import streamlit as st

from back_office import month_label, months_up_to, net_paid, rate_text, statement_csv
from common import money, page_header, page_setup, plain, store
from orderdesk.config import today
from orderdesk.rules.commissions import Statement, commission_statement


def summary_row(partner: dict, statement: Statement, orders: list[dict]) -> dict:
    """One line of the summary table. Money is shown as text, so the pence are exact."""
    return {
        "Partner": partner["name"],
        "Referred orders": sum(1 for order in orders if order["partner_id"] == partner["partner_id"]),
        "Paid invoices": len(statement.lines),
        "Net paid": money(net_paid(statement)),
        "Rate": rate_text(partner["commission_rate"]),
        "Commission": money(statement.total),
    }


def statement_lines(statement: Statement) -> list[dict]:
    return [{"Order": line["order_id"], "Invoice": line["invoice_no"], "Paid on": line["paid_date"],
             "Net": money(line["net"]), "Rate": rate_text(line["rate"]), "Commission": money(line["commission"])}
            for line in statement.lines]


def show_statement(partner: dict, statement: Statement) -> None:
    """A partner's invoices for the month, and their statement to download."""
    with st.expander(f"{plain(partner['name'])}: {money(statement.total)}"):  # labels apply Markdown
        if statement.lines:
            st.dataframe(statement_lines(statement), hide_index=True, alt="This partner's paid invoices this month")
        else:
            st.caption(f"No invoices for this partner's orders were paid in {month_label(statement.month)}.")
        st.download_button("Download statement (CSV)", data=statement_csv(partner, statement),
                           file_name=f"commission-{partner['partner_id']}-{statement.month}.csv", mime="text/csv",
                           key=f"statement_{partner['partner_id']}", on_click="ignore", icon=":material/download:")


page_setup("Commissions", ":material/handshake:")
page_header("Commissions", "What each trade partner has earned, from invoices paid in the month. "
                           "Fixed rules work it out, never AI.")

month_col, total_col = st.columns([1, 2], vertical_alignment="bottom")
month = month_col.selectbox("Month", months_up_to(today()), format_func=month_label, key="month")  # newest first

sheet = store()
partners, orders, invoices = sheet.read("Partners"), sheet.read("Orders"), sheet.read("Invoices")
if not partners:
    st.info("No partners in the Sheet yet.")
    st.stop()

statements, problems = [], []
for partner in sorted(partners, key=lambda row: row["partner_id"]):
    try:
        statements.append((partner, commission_statement(partner, orders, invoices, month)))
    except InvalidOperation:  # a rate or invoice amount typed as words, e.g. "10 percent"
        problems.append(partner)

total = sum((statement.total for _partner, statement in statements), Decimal("0.00"))
total_col.metric(f"Commission due for {month_label(month)}", money(total), border=True)
for partner in problems:
    st.warning(f"{partner['partner_id']}: the commission rate or an invoice amount in the Sheet isn't a plain "
               "number, so this partner's statement can't be worked out. Please correct it in the Sheet.")

st.dataframe([summary_row(partner, statement, orders) for partner, statement in statements], hide_index=True,
             alt="Commission due to each trade partner this month")  # alt: the table's name for screen readers
st.caption("Referred orders counts every order the partner has sent us. "
           "The other columns count only invoices paid in the chosen month.")

st.subheader("Statements")
for partner, statement in statements:
    show_statement(partner, statement)
