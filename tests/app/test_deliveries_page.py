"""Deliveries: the planner proposes a week, a person moves orders around, and only "Confirm plan" writes."""

from datetime import date

from back_office import day_date, load_percent, upcoming_weeks

DELIVERIES_PAGE = "pages/5_Deliveries.py"
DEMO_WEEK_ORDERS = 11  # orders "Ready for delivery" in 2027-W01 in the demo data


def open_deliveries(store, open_page):
    return open_page(store, DELIVERIES_PAGE).run()


def plan_this_week(app):
    return app.button(key="plan").click().run()


def confirm(app):
    return app.button(key="confirm").click().run()


def move(app, order_id: str, day: str, van_id: str):
    app.selectbox(key="move_order").select(order_id)
    app.selectbox(key="move_day").select(day)
    app.selectbox(key="move_van").select(van_id)
    return app.button(key="move").click().run()


def all_text(app) -> str:
    """Markdown, captions, plain text and link labels, in one string to search (order IDs may be links)."""
    return "\n".join(element.value for element in [*app.markdown, *app.caption, *app.text, *app.page_link])


def week_rows(store, week: str = "2027-W01") -> list[dict]:
    return [row for row in store.read("Deliveries") if row["plan_week"] == week]


def status_of(store, order_id: str) -> str:
    return next(row["status"] for row in store.read("Orders") if row["order_id"] == order_id)


def stops_of(plan, day: str, van_id: str) -> list[str]:
    van_day = next(vd for vd in plan.van_days if vd.day == day and vd.van_id == van_id)
    return [stop.order_id for stop in van_day.stops]


# --- Small helpers, tested directly ---------------------------------------------------------

def test_upcoming_weeks_start_with_this_week():
    assert upcoming_weeks(date(2026, 12, 16), 5) == ["2026-W51", "2026-W52", "2026-W53", "2027-W01", "2027-W02"]


def test_day_date_finds_the_calendar_day_of_a_plan_day():
    assert day_date("2027-W01", "Mon") == date(2027, 1, 4)
    assert day_date("2027-W01", "Fri") == date(2027, 1, 8)


def test_load_percent_is_a_whole_number_and_can_go_over_100():
    assert load_percent(4.75, 9.5) == 50
    assert load_percent(11, 10) == 110
    assert load_percent(0, 0) == 0
    assert load_percent(1, 0) == 100  # a van with no capacity typed in counts as full


# --- The page --------------------------------------------------------------------------------

def test_page_opens_on_the_demo_week_and_planning_writes_nothing(seeded_store, open_page):
    before = seeded_store.read("Orders")

    app = open_deliveries(seeded_store, open_page)
    assert not app.exception
    assert app.selectbox(key="week").value == "2027-W01"

    plan_this_week(app)
    assert not app.exception
    assert seeded_store.read("Deliveries") == []
    assert seeded_store.read("Orders") == before


def test_plan_shows_van_cards_with_driver_loads_stops_and_warnings(seeded_store, open_page):
    app = plan_this_week(open_deliveries(seeded_store, open_page))

    text = all_text(app)
    assert "**V3** · Luton" in text
    assert "Driver: Dean Fletcher" in text
    assert any(bar.text.startswith("Volume") for bar in app.progress)
    assert any(bar.text.startswith("Weight") for bar in app.progress)
    assert "HM-1017" in text
    assert "1. 08:44 · Dorking & Reigate · RH2 9AW" in text  # stop number, ETA, area and postcode
    assert any("two-person lift" in warning.value for warning in app.warning)


def test_confirm_writes_deliveries_rows_and_books_the_orders(seeded_store, open_page):
    app = confirm(plan_this_week(open_deliveries(seeded_store, open_page)))

    assert not app.exception
    assert len(week_rows(seeded_store)) == DEMO_WEEK_ORDERS
    assert status_of(seeded_store, "HM-1017") == "Delivery booked"
    assert f"{DEMO_WEEK_ORDERS} deliveries" in app.success[0].value


def test_an_order_changed_in_the_sheet_is_skipped_and_named(seeded_store, open_page):
    app = plan_this_week(open_deliveries(seeded_store, open_page))
    seeded_store.update("Orders", {"order_id": "HM-1042"}, {"status": "On hold (call first)"})  # typed in the Sheet

    confirm(app)

    assert not app.exception
    skipped = next(warning.value for warning in app.warning if warning.value.startswith("HM-1042 was skipped"))
    assert "it is now 'On hold \\(call first\\)'" in skipped  # the typed status, shown plainly
    assert "HM-1042" not in [row["order_id"] for row in week_rows(seeded_store)]
    assert len(week_rows(seeded_store)) == DEMO_WEEK_ORDERS - 1
    assert status_of(seeded_store, "HM-1042") == "On hold (call first)"


def test_confirm_is_switched_off_once_the_week_has_deliveries(seeded_store, open_page):
    app = plan_this_week(confirm(plan_this_week(open_deliveries(seeded_store, open_page))))

    assert app.button(key="confirm").disabled
    assert any("already has 11 confirmed deliveries" in warning.value for warning in app.warning)


def test_moving_an_order_changes_the_plan_but_not_the_sheet(seeded_store, open_page):
    app = plan_this_week(open_deliveries(seeded_store, open_page))
    assert "HM-1042" in stops_of(app.session_state["delivery_plan"], "Mon", "V1")

    move(app, "HM-1042", "Wed", "V1")

    assert not app.exception
    plan = app.session_state["delivery_plan"]
    assert "HM-1042" in stops_of(plan, "Wed", "V1")
    assert "HM-1042" not in stops_of(plan, "Mon", "V1")
    assert seeded_store.read("Deliveries") == []


def test_moving_to_a_van_with_no_driver_that_day_says_why(seeded_store, open_page):
    seeded_store.replace_all("Drivers", [
        {"driver_id": "DR1", "name": "Dean Fletcher", "can_drive": "V1,V3", "works_days": "Mon,Tue,Wed,Thu,Fri"},
        {"driver_id": "DR2", "name": "Marek Nowak", "can_drive": "V2", "works_days": "Fri"},
    ])
    app = plan_this_week(open_deliveries(seeded_store, open_page))

    move(app, "HM-1042", "Mon", "V2")

    assert not app.exception
    assert "no van V2 with a driver on Mon" in app.warning[-1].value


def test_an_order_deleted_from_the_sheet_is_skipped_and_named(seeded_store, open_page):
    app = plan_this_week(open_deliveries(seeded_store, open_page))
    planned = {stop.order_id for van_day in app.session_state["delivery_plan"].van_days for stop in van_day.stops}
    # HM-1046 is Monday V1's second stop. Every order is checked before any write,
    # so it is skipped and named, and no order is left booked without a Deliveries row.
    seeded_store.replace_all("Orders", [row for row in seeded_store.read("Orders") if row["order_id"] != "HM-1046"])

    confirm(app)

    assert not app.exception
    assert any(warning.value == "HM-1046 was skipped: it is no longer in the Sheet, so it was not booked."
               for warning in app.warning)
    booked = {row["order_id"] for row in seeded_store.read("Orders")
              if row["order_id"] in planned and row["status"] == "Delivery booked"}
    assert booked == {row["order_id"] for row in week_rows(seeded_store)}  # nothing booked without its row
    assert booked == planned - {"HM-1046"}


def test_van_and_driver_names_are_shown_as_typed_not_as_markdown(seeded_store, open_page):
    seeded_store.replace_all("Vans", [{**van, "name": "Luton [big](http://x)"} if van["van_id"] == "V3" else van
                                      for van in seeded_store.read("Vans")])
    seeded_store.replace_all("Drivers", [{**driver, "name": "**Dean**"} if driver["driver_id"] == "DR1" else driver
                                         for driver in seeded_store.read("Drivers")])

    app = plan_this_week(open_deliveries(seeded_store, open_page))

    text = all_text(app)
    assert "**V3** · Luton \\[big\\]\\(http\\:" in text
    assert "Driver: \\*\\*Dean\\*\\*" in text


def test_page_with_an_empty_sheet_plans_nothing_without_crashing(empty_store, open_page):
    app = plan_this_week(open_deliveries(empty_store, open_page))

    assert not app.exception
    assert "No van has a driver on this day." in all_text(app)
