"""Deliveries: the planner proposes a week, Sam moves orders around, and only "Confirm plan" writes.

The plan lives in this browser session (st.session_state["delivery_plan"]) while Sam
works on it. Nothing reaches the Sheet until "Confirm plan" is clicked.
"""

import streamlit as st

from back_office import DEFAULT_WEEK, day_date, load_percent, upcoming_weeks
from common import catalogue, flash, order_link, page_header, page_setup, plain, show_flash, store
from orderdesk.config import today
from orderdesk.delivery.planner import DAYS, READY, Plan, VanDay, confirm_plan, move_order, plan_week


# --- Making and changing the plan (kept in the session, not the Sheet) ---------------------------

def make_plan(week: str) -> None:
    """Ask the planner for a proposal. It only reads the Sheet."""
    sheet = store()
    st.session_state["delivery_plan"] = plan_week(
        week, sheet.read("Orders"), sheet.read("OrderItems"), sheet.read("Customers"), sheet.read("Vans"),
        sheet.read("Drivers"), sheet.read("Postcodes"), catalogue())
    st.session_state.pop("delivery_confirmed", None)  # an older confirmation no longer applies


def move_form(plan: Plan) -> None:
    """Move one order to another day and van. Over capacity is allowed: it shows as a warning."""
    movable = sorted([stop.order_id for van_day in plan.van_days for stop in van_day.stops]
                     + list(plan.unplaced_stops))
    vans = sorted({van_day.van_id for van_day in plan.van_days})
    if not movable or not vans:
        return
    with st.form("move_form"):
        st.markdown("**Move an order**")
        order_col, day_col, van_col = st.columns(3)
        order_id = order_col.selectbox("Order", movable, key="move_order")
        day = day_col.selectbox("Day", DAYS, format_func=lambda name: day_name(plan.week, name), key="move_day")
        van_id = van_col.selectbox("Van", vans, key="move_van")
        if st.form_submit_button("Move order", key="move", icon=":material/swap_horiz:"):
            try:
                st.session_state["delivery_plan"] = move_order(plan, order_id, day, van_id)
            except ValueError as error:  # e.g. that van has no driver that day
                st.warning(f"Can't move {order_id}: {error}.")
                return
            flash("success", f"Moved {order_id} to {van_id} on {day}. Nothing is saved until you confirm the plan.")
            st.rerun()


def confirm(plan: Plan) -> None:
    """Write the plan to the Deliveries tab and book each order, then remember what happened."""
    try:
        skipped = confirm_plan(store(), plan)
    except ValueError:  # the week was confirmed meanwhile, say in another browser tab
        st.error(f"{plan.week} already has confirmed deliveries in the Sheet, so nothing was written. "
                 "Reload the page to see them.")
        return
    placed = sum(len(van_day.stops) for van_day in plan.van_days)
    statuses = {row["order_id"]: row["status"] for row in store().read("Orders")}
    st.session_state["delivery_confirmed"] = {
        "week": plan.week, "booked": placed - len(skipped),
        "skipped": [(order_id, statuses.get(order_id)) for order_id in skipped]}  # None: deleted from the Sheet
    del st.session_state["delivery_plan"]  # it is in the Sheet now; this stops it being confirmed twice
    st.rerun()


# --- Showing the plan ------------------------------------------------------------------------------

def day_name(week: str, day: str) -> str:
    """("2027-W01", "Mon") -> "Mon 4 Jan", so Sam sees the real date."""
    when = day_date(week, day)
    return f"{day} {when.day} {when:%b}"


def show_confirmed(week: str) -> None:
    """After "Confirm plan": what was booked, and every order that was skipped, by name. Never silently."""
    confirmed = st.session_state.get("delivery_confirmed")
    if not confirmed or confirmed["week"] != week:
        return
    st.success(f"Plan for {week} confirmed: {confirmed['booked']} deliveries written to the Deliveries tab.")
    for order_id, status in confirmed["skipped"]:
        if status is None:
            st.warning(f"{order_id} was skipped: it is no longer in the Sheet, so it was not booked.")
        else:
            st.warning(f"{order_id} was skipped: its status changed in the Sheet after the plan was made "
                       f"(it is now '{plain(status)}', not '{READY}'), so it was not booked.")


def van_card(van_day: VanDay, van_names: dict[str, str], driver_names: dict[str, str]) -> None:
    """One van on one day: driver, how full it is, warnings, and its stops in driving order."""
    with st.container(border=True):
        # Van and driver names are typed in the Sheet, so plain() stops Markdown acting on them.
        st.markdown(f":material/local_shipping: **{plain(van_day.van_id)}** · {plain(van_names.get(van_day.van_id))}")
        st.caption(f"Driver: {plain(driver_names.get(van_day.driver_id, van_day.driver_id or 'none'))}")
        volume = load_percent(van_day.volume_used, van_day.capacity_m3)
        weight = load_percent(van_day.weight_used, van_day.payload_kg)
        # The bar stops at 100%; the text and the warnings say by how much a van is over.
        st.progress(min(volume, 100),
                    text=f"Volume {volume}% ({van_day.volume_used:.1f} of {van_day.capacity_m3:.1f} m³)")
        st.progress(min(weight, 100),
                    text=f"Weight {weight}% ({van_day.weight_used:.0f} of {van_day.payload_kg:.0f} kg)")
        if van_day.warnings:
            st.warning("; ".join(van_day.warnings))
        if not van_day.stops:
            st.caption("No stops.")
        for number, stop in enumerate(van_day.stops, start=1):
            st.text(f"{number}. {stop.eta} · {stop.area} · {stop.postcode}")  # plain text: no Markdown
            order_link(stop.order_id)


def show_plan(plan: Plan, van_names: dict[str, str], driver_names: dict[str, str]) -> None:
    for day in DAYS:
        st.subheader(day_name(plan.week, day))
        todays = [van_day for van_day in plan.van_days if van_day.day == day]
        if not todays:
            st.caption("No van has a driver on this day.")
            continue
        for column, van_day in zip(st.columns(len(todays)), todays):
            with column:
                van_card(van_day, van_names, driver_names)

    st.subheader("Unplaced")
    if not plan.unplaced:
        st.caption("Every order ready for this week has a place.")
    for order_id, reason in plan.unplaced:
        with st.container(border=True, gap="xsmall"):
            order_link(order_id)
            st.text(reason)


# --- The page --------------------------------------------------------------------------------------

page_setup("Deliveries", ":material/local_shipping:")
show_flash()
page_header("Deliveries", "The planner suggests who takes which orders on which day. "
                          "Move orders if you know better, then confirm.")

weeks = upcoming_weeks(today())
week_col, plan_col = st.columns([1, 2], vertical_alignment="bottom")
week = week_col.selectbox("Week", weeks, index=weeks.index(DEFAULT_WEEK) if DEFAULT_WEEK in weeks else 0, key="week")
show_confirmed(week)

already = [row for row in store().read("Deliveries") if row["plan_week"] == week]
if already:
    # Orders booked last time are no longer "Ready for delivery", so a second plan would leave them out,
    # and confirm_plan refuses a week that already has rows. Confirm stays off until a person clears the week.
    st.warning(f"{week} already has {len(already)} confirmed deliveries in the Deliveries tab, so Confirm is "
               "switched off for this week. To change this week, edit the Deliveries tab in the Sheet.")

if plan_col.button("Plan this week", key="plan", type="primary", icon=":material/local_shipping:"):
    make_plan(week)

plan = st.session_state.get("delivery_plan")
if plan is None or plan.week != week:
    st.caption(f"Press 'Plan this week' to see a proposed plan for {week}.")
else:
    sheet = store()
    van_names = {row["van_id"]: row["name"] for row in sheet.read("Vans")}
    driver_names = {row["driver_id"]: row["name"] for row in sheet.read("Drivers")}
    show_plan(plan, van_names, driver_names)
    move_form(plan)
    if st.button("Confirm plan", key="confirm", type="primary", disabled=bool(already), icon=":material/check:",
                 help="Writes the plan to the Deliveries tab and marks each order 'Delivery booked'."):
        confirm(plan)
