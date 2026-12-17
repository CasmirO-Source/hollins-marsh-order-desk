"""The Orders page: find an order, see what's missing, price it, chase it, and ask about it.

Most tests use a small workbook with one customer and one order, so each
check is easy to read. The search test uses the full demo data.
"""

from orderdesk.ai.schemas import AskAnswer, DraftResult
from orderdesk.seed.cast import MISMATCHED_QUOTE_ORDERS

ORDERS_PAGE = "pages/2_Orders.py"
CHANGED = "This order changed in the Sheet since you opened it. Reload and try again."

JO = {"customer_id": "C-0001", "name": "Jo Fletcher", "email": "jo@example.com", "phone": "07700 900123",
      "instagram": "@jo.makes", "postcode": "SW18 2PT"}
ORDER = {"order_id": "HM-1001", "customer_id": "C-0001", "created": "2026-12-01", "status": "Spec in progress",
         "project_name": "Family bathroom", "delivery_postcode": "SW18 2PT", "target_delivery_week": "2027-W03",
         "fitting": "no"}
# Every required detail filled in with catalogue names, so the rules can price it.
# 600 mm vanity £950 + Carrara £420 + basin £150 + mono mixer £150 + slotted waste £22 + delivery £95
# = £1,787.00 net, £357.40 VAT, £2,144.40 in all.
COMPLETE_ITEM = {"order_id": "HM-1001", "item_no": 1, "product": "Vanity unit", "width_mm": 600, "depth_mm": 450,
                 "height_mm": 850, "paint_colour": "Lamp Black", "stone_top": "Carrara Marble",
                 "basin": "Oval countertop basin", "taps": "Mono mixer, chrome", "waste": "Slotted waste"}
MESSAGES = [
    {"message_id": "M-00001", "received_at": "2026-12-02 09:00", "channel": "email", "sender": "jo@example.com",
     "sender_name": "Jo Fletcher", "body": "We'd like a vanity unit, 600 wide.", "processed": "yes",
     "matched_order_id": "HM-1001"},
    {"message_id": "M-00002", "received_at": "2026-12-05 18:30", "channel": "whatsapp", "sender": "07700 900123",
     "sender_name": "Jo Fletcher", "body": "Lamp Black please!", "processed": "yes", "matched_order_id": "HM-1001"},
]
CHANGE = {"change_id": "SC-00001", "order_id": "HM-1001", "item_no": 1, "field": "paint_colour", "old_value": "",
          "new_value": "Lamp Black", "source_message_id": "M-00002", "quote": "Lamp Black please!",
          "approved_by": "Sam", "approved_at": "2026-12-05 19:00"}


def item(**changes) -> dict:
    return {**COMPLETE_ITEM, **changes}


def one_order(make_store, items=None, **tabs):
    """A workbook with Jo's order HM-1001. Pass items=[] for an order with no items."""
    rows = {"Customers": [JO], "Orders": [ORDER], "OrderItems": [item()] if items is None else items}
    return make_store(**{**rows, **tabs})


def open_order(open_page, store, order_id: str = "HM-1001"):
    """The Orders page opened as ?order=HM-1001, as links from other pages do."""
    app = open_page(store, ORDERS_PAGE)
    app.query_params["order"] = order_id
    return app.run()


def all_text(app) -> str:
    """Every piece of text on the page, in one string to search."""
    elements = [*app.title, *app.header, *app.subheader, *app.markdown, *app.caption, *app.text, *app.page_link,
                *app.info, *app.warning, *app.error]
    return "\n".join(element.value for element in elements)


def result_ids(app) -> list[str]:
    """The order IDs listed in the search results (each one is a button that opens the order)."""
    return [button.label for button in app.button if button.key and button.key.startswith("open_")]


def the_order(store, order_id: str = "HM-1001") -> dict:
    return next(row for row in store.read("Orders") if row["order_id"] == order_id)


def warnings(app) -> str:
    return "\n".join(element.value for element in [*app.warning, *app.error])


# --- Finding an order -------------------------------------------------------------------------

def test_search_by_postcode_finds_the_seeded_order(seeded_store, open_page):
    app = open_page(seeded_store, ORDERS_PAGE).run()
    assert not app.exception

    app.text_input(key="search").input("sw18 2pt").run()  # lower case and the space don't matter

    assert not app.exception
    assert "HM-1001" in result_ids(app)  # Hannah Whitlock's family bathroom
    assert "HM-1002" not in result_ids(app)


def test_clicking_a_result_opens_the_order_and_puts_it_in_the_address(make_store, open_page):
    app = open_page(one_order(make_store), ORDERS_PAGE).run()

    app.button(key="open_HM-1001").click().run()

    assert not app.exception
    assert app.query_params["order"] == "HM-1001"  # so it stays open after the next click, and on reload
    assert app.header[0].value == "HM-1001"


def test_search_matches_name_phone_email_and_instagram_ignoring_case_and_spaces(make_store, open_page):
    other = {"customer_id": "C-0002", "name": "Sam Okafor", "email": "sam@example.com", "phone": "07700 900456",
             "postcode": "GU7 1QX"}
    store = make_store(Customers=[JO, other],
                       Orders=[ORDER, {**ORDER, "order_id": "HM-1002", "customer_id": "C-0002",
                                       "delivery_postcode": "GU7 1QX"}])
    app = open_page(store, ORDERS_PAGE).run()

    for search in ["hm-1001", "JO FLETCHER", "07700900123", "jo@EXAMPLE", "@jo.makes", "SW182PT"]:
        app.text_input(key="search").input(search).run()
        assert result_ids(app) == ["HM-1001"], search


def test_status_filter_narrows_the_results(make_store, open_page):
    store = make_store(Customers=[JO], Orders=[ORDER, {**ORDER, "order_id": "HM-1002", "status": "Paid"}])
    app = open_page(store, ORDERS_PAGE).run()
    assert sorted(result_ids(app)) == ["HM-1001", "HM-1002"]

    app.selectbox(key="status_filter").select("Paid").run()

    assert result_ids(app) == ["HM-1002"]


def test_an_order_number_typed_twice_in_the_sheet_is_listed_once(make_store, open_page):
    store = make_store(Customers=[JO], Orders=[ORDER, {**ORDER, "project_name": "Copied row"}])
    app = open_page(store, ORDERS_PAGE).run()

    assert not app.exception
    assert result_ids(app) == ["HM-1001"]


def test_an_empty_sheet_shows_an_empty_state(empty_store, open_page):
    app = open_page(empty_store, ORDERS_PAGE).run()

    assert not app.exception
    assert "No orders in the Sheet yet." in all_text(app)


def test_an_unknown_order_number_says_so(make_store, open_page):
    app = open_order(open_page, one_order(make_store), "HM-9999")

    assert not app.exception
    assert "There's no order with that number in the Sheet." in all_text(app)


# --- The order: header, items and what's missing ----------------------------------------------

def test_order_header_shows_customer_status_partner_week_and_suggested_next(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")],
                      Orders=[{**ORDER, "partner_id": "P-01"}],
                      Partners=[{"partner_id": "P-01", "name": "Studio Fenwick Interiors"}])
    app = open_order(open_page, store)

    assert not app.exception
    text = all_text(app)
    assert "HM-1001" in text
    assert "Jo Fletcher · Family bathroom" in text
    assert "Spec in progress" in text
    assert "Studio Fenwick Interiors" in text
    assert "2027-W03" in text
    assert "Suggested next: Awaiting customer" in text


def test_items_show_confirmed_pending_and_missing_markers(make_store, open_page):
    pending = {"suggestion_id": "S-00001", "message_id": "M-00002", "order_id": "HM-1001", "item_no": 1,
               "type": "field_update", "field": "stone_top", "value": "Carrara Marble", "state": "pending"}
    store = one_order(make_store, items=[item(paint_colour="", stone_top="")], Suggestions=[pending])
    app = open_order(open_page, store)

    assert not app.exception
    text = all_text(app)
    assert "✓ Product: Vanity unit" in text
    assert "✓ Width: 600 mm" in text
    assert "✗ Paint colour: missing" in text
    assert "⏳ Stone top: Carrara Marble, waiting for approval" in text
    assert "✓ Handles: standard" in text  # blank handles means the standard handle


def test_still_needed_lists_only_what_the_customer_must_still_tell_us(make_store, open_page):
    pending = {"suggestion_id": "S-00001", "message_id": "M-00002", "order_id": "HM-1001", "item_no": 1,
               "type": "field_update", "field": "stone_top", "value": "Carrara Marble", "catalogue_check": "ok",
               "state": "pending"}
    store = one_order(make_store, items=[item(paint_colour="", stone_top="", taps="")], Suggestions=[pending])
    app = open_order(open_page, store)

    text = all_text(app)
    assert "Item 1 (Vanity unit): paint colour, taps" in text  # the stone top is waiting for approval instead


def test_a_colour_we_do_not_make_is_still_needed_but_shown_as_waiting(make_store, open_page):
    pending = {"suggestion_id": "S-00001", "message_id": "M-00002", "order_id": "HM-1001", "item_no": 1,
               "type": "field_update", "field": "paint_colour", "value": "Stiffkey Blue",
               "catalogue_check": "not_in_catalogue", "state": "pending"}
    store = one_order(make_store, items=[item(paint_colour="")], Suggestions=[pending])
    app = open_order(open_page, store)

    text = all_text(app)
    assert "⏳ Paint colour: Stiffkey Blue, waiting for approval" in text  # the Inbox still has to decide it
    assert "Item 1 (Vanity unit): paint colour" in text  # but the customer must still pick one of ours
    assert not app.button(key="draft_chase").disabled


def test_a_cabinet_is_not_chased_for_basin_details(make_store, open_page):
    cabinet = {"order_id": "HM-1001", "item_no": 1, "product": "Mirror cabinet", "width_mm": 600, "depth_mm": 200,
               "height_mm": 700, "paint_colour": "Lamp Black"}
    app = open_order(open_page, one_order(make_store, items=[cabinet]))

    text = all_text(app)
    assert "✓ Basin: not needed" in text
    assert "Nothing: every detail the factory needs is in the Sheet or waiting for approval." in text


def test_an_order_with_no_items_shows_an_empty_state(make_store, open_page):
    app = open_order(open_page, one_order(make_store, items=[]))

    assert not app.exception
    assert "No items on this order yet." in all_text(app)
    assert app.button(key="calculate_quote").disabled
    assert app.button(key="draft_chase").disabled


# --- Status -------------------------------------------------------------------------------------

def test_save_status_writes_the_chosen_status(make_store, open_page):
    store = one_order(make_store)
    app = open_order(open_page, store)

    app.selectbox(key="status_HM-1001_Spec in progress").select("Quoted")
    app.button(key="save_status").click().run()

    assert not app.exception
    assert the_order(store)["status"] == "Quoted"
    assert [toast.value for toast in app.toast] == ["Status saved: Quoted."]


def test_save_status_refuses_when_the_sheet_changed_since_the_page_was_opened(make_store, open_page):
    store = one_order(make_store)
    app = open_order(open_page, store)
    store.update("Orders", {"order_id": "HM-1001"}, {"status": "Awaiting customer"})  # someone types in the Sheet

    app.selectbox(key="status_HM-1001_Spec in progress").select("Quoted")
    app.button(key="save_status").click().run()

    assert not app.exception
    assert CHANGED in warnings(app)
    assert the_order(store)["status"] == "Awaiting customer"  # their edit wins


def test_a_hand_typed_status_is_shown_and_must_be_replaced_by_one_from_the_list(make_store, open_page):
    store = one_order(make_store, Orders=[{**ORDER, "status": "On hold"}])
    app = open_order(open_page, store)
    assert "On hold" in all_text(app)

    app.button(key="save_status").click().run()  # nothing chosen in the box

    assert not app.exception
    assert "Choose a status first." in warnings(app)
    assert the_order(store)["status"] == "On hold"  # never overwritten with a blank


# --- Quote and adjustments ----------------------------------------------------------------------

def test_calculate_quote_is_disabled_with_the_reason_while_fields_are_missing(make_store, open_page):
    app = open_order(open_page, one_order(make_store, items=[item(paint_colour="", waste="")]))

    button = app.button(key="calculate_quote")
    assert button.disabled
    assert "Can't price yet: item 1 needs paint colour, waste." in all_text(app)


def test_calculate_quote_saves_the_total_and_shows_the_lines(make_store, open_page):
    store = one_order(make_store)
    app = open_order(open_page, store)
    assert not app.button(key="calculate_quote").disabled

    app.button(key="calculate_quote").click().run()

    assert not app.exception
    assert the_order(store)["quote_total_inc_vat"] == 2144.40
    assert [toast.value for toast in app.toast] == ["Quote saved: £2,144.40 including VAT."]
    lines = app.dataframe[0].value
    assert "Carrara Marble (stone top)" in list(lines["Description"])
    assert "Total £2,144.40" in all_text(app)


def test_a_bespoke_width_gets_a_plain_message_instead_of_a_price(make_store, open_page):
    store = one_order(make_store, items=[item(width_mm=2000)])
    app = open_order(open_page, store)

    app.button(key="calculate_quote").click().run()

    assert not app.exception
    assert "Item 1 is wider than our widest standard size, so a person must price it." in warnings(app)
    assert the_order(store)["quote_total_inc_vat"] is None


def test_a_misspelt_product_gets_a_plain_message(make_store, open_page):
    store = one_order(make_store, items=[item(product="Vanity unti")])
    app = open_order(open_page, store)

    app.button(key="calculate_quote").click().run()

    assert not app.exception
    assert "is not in the catalogue" in warnings(app)


def test_saved_total_that_disagrees_with_the_rules_is_pointed_out(make_store, open_page):
    store = one_order(make_store, Orders=[{**ORDER, "quote_total_inc_vat": 2184.40}])
    app = open_order(open_page, store)

    assert not app.exception
    expected = "The total saved on the order (£2,184\\.40) differs from what the rules give now (£2,144.40)"
    assert expected in warnings(app)
    assert "add an adjustment" in warnings(app) and "Calculate quote" in warnings(app)  # both remedies named


def test_a_demo_order_whose_saved_total_is_40_pounds_high_says_so(seeded_store, open_page):
    app = open_order(open_page, seeded_store, MISMATCHED_QUOTE_ORDERS[0])

    assert not app.exception
    assert "differs from what the rules give now" in warnings(app)
    assert len(app.dataframe[0].value) > 2  # the quote lines behind the total


def test_changing_an_agreed_total_needs_a_tick_first(seeded_store, open_page):
    """HM-1015 is delivered, so its £6,886.00 is the price agreed with the customer.
    Calculate quote stays blocked until the person ticks that they mean to change it."""
    app = open_order(open_page, seeded_store, "HM-1015")
    confirm = app.checkbox[0]
    assert confirm.label == "Change the agreed total from £6,886\\.00 to £6,846.00"  # the Sheet's figure, escaped
    assert app.button(key="calculate_quote").disabled

    confirm.check().run()
    assert not app.button(key="calculate_quote").disabled
    app.button(key="calculate_quote").click().run()

    assert not app.exception
    assert the_order(seeded_store, "HM-1015")["quote_total_inc_vat"] == 6846.00
    assert [toast.value for toast in app.toast] == ["Quote saved: the total changed from £6,886\\.00 to £6,846.00."]


def test_an_order_not_yet_quoted_needs_no_tick(make_store, open_page):
    store = one_order(make_store, Orders=[{**ORDER, "quote_total_inc_vat": 2184.40}])  # Spec in progress
    app = open_order(open_page, store)
    assert not app.checkbox
    assert not app.button(key="calculate_quote").disabled


def test_calculate_quote_refuses_when_the_total_changed_after_the_page_showed_it(make_store, open_page):
    store = one_order(make_store, Orders=[{**ORDER, "quote_total_inc_vat": 2184.40}])
    app = open_order(open_page, store)
    store.update("Orders", {"order_id": "HM-1001"}, {"quote_total_inc_vat": 2200})  # typed in the Sheet meanwhile

    app.button(key="calculate_quote").click().run()

    assert CHANGED in warnings(app)
    assert the_order(store)["quote_total_inc_vat"] == 2200


def test_a_money_cell_that_is_not_a_number_gets_a_plain_message(make_store, open_page):
    adjustment = {"adjustment_id": "A-0001", "order_id": "HM-1001", "description": "Cut-out",
                  "amount_ex_vat": "forty pounds", "reason": "Pipes"}  # typed by hand in the Sheet
    store = one_order(make_store, Orders=[{**ORDER, "quote_total_inc_vat": 2144.40}], OrderAdjustments=[adjustment])
    app = open_order(open_page, store)
    assert not app.exception
    assert "The lines can't be shown until the order can be priced." in all_text(app)

    app.button(key="calculate_quote").click().run()

    assert not app.exception
    assert "isn't a plain number" in warnings(app)
    assert the_order(store)["quote_total_inc_vat"] == 2144.40


def test_sheet_text_in_the_quote_and_chase_panels_is_escaped(make_store, open_page):
    store = one_order(make_store, items=[item(product="**Vanity** unti")],
                      Orders=[{**ORDER, "quote_total_inc_vat": "about [x](http://evil.example)"}],
                      Drafts=[draft("D-00001", "HM-1001", "Hi", "[y](http://evil.example)", state="**sent**")])
    app = open_order(open_page, store)
    app.button(key="calculate_quote").click().run()

    assert not app.exception
    shown = "\n".join(element.value for element in [*app.markdown, *app.caption, *app.warning])
    assert "](http" not in shown and "**sent**" not in shown and "**Vanity**" not in shown
    assert "about \\[x\\]" in shown and "\\*\\*sent\\*\\*" in shown and "\\*\\*Vanity\\*\\*" in shown


def test_adjustment_form_appends_a_row(make_store, open_page):
    store = one_order(make_store)
    app = open_order(open_page, store)

    app.text_input(key="adj_description_HM-1001").input("Cut-out for pipework")
    app.number_input(key="adj_amount_HM-1001").set_value(85.5)
    app.text_input(key="adj_reason_HM-1001").input("Pipes come up through the plinth")
    app.button(key="add_adjustment").click().run()

    assert not app.exception
    rows = store.read("OrderAdjustments")
    assert len(rows) == 1
    assert rows[0]["adjustment_id"] == "A-0001"
    assert (rows[0]["order_id"], rows[0]["description"], rows[0]["amount_ex_vat"]) == (
        "HM-1001", "Cut-out for pipework", 85.5)
    assert (rows[0]["reason"], rows[0]["added_by"]) == ("Pipes come up through the plinth", "Priya")
    assert app.text_input(key="adj_description_HM-1001").value == ""  # the form is ready for the next one


def test_adjustment_needs_a_description_a_reason_and_an_amount(make_store, open_page):
    store = one_order(make_store)
    app = open_order(open_page, store)

    app.text_input(key="adj_description_HM-1001").input("Discount")
    app.button(key="add_adjustment").click().run()

    assert not app.exception
    assert "Give the adjustment a description, an amount and a reason." in warnings(app)
    assert store.read("OrderAdjustments") == []
    assert app.text_input(key="adj_description_HM-1001").value == "Discount"  # nothing typed is lost


# --- Chase drafts -------------------------------------------------------------------------------

def draft(draft_id: str, order_id: str, body: str, created_at: str, state: str = "draft") -> dict:
    return {"draft_id": draft_id, "order_id": order_id, "message_id": "M-00002", "channel": "whatsapp",
            "body": body, "created_at": created_at, "state": state}


def test_chase_panel_shows_the_latest_draft_and_never_a_new_enquirys_draft(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")], Drafts=[
        draft("D-00001", "HM-1001", "Older draft", "2026-12-03 10:00"),
        draft("D-00002", "", "Hello stranger, what size?", "2026-12-04 10:00"),  # an enquiry not yet approved
        draft("D-00003", "HM-1001", "Which paint colour would you like?", "2026-12-05 10:00"),
    ])
    app = open_order(open_page, store)

    assert not app.exception
    assert app.text_area(key="draft_text_D-00003").value == "Which paint colour would you like?"
    assert "Hello stranger" not in all_text(app)
    assert len(app.text_area) == 1


def test_draft_a_new_chase_saves_claudes_draft_for_the_order(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")], Inbox=MESSAGES)
    app = open_order(open_page, store)

    app.button(key="draft_chase").click().run()

    assert not app.exception
    [saved] = store.read("Drafts")
    assert (saved["draft_id"], saved["order_id"], saved["state"]) == ("D-00001", "HM-1001", "draft")
    assert saved["body"] == "Thanks! Could you confirm the width?"  # what the pretend Claude writes
    assert (saved["channel"], saved["message_id"]) == ("whatsapp", "M-00002")  # same channel as their last message
    assert app.text_area(key="draft_text_D-00001").value == "Thanks! Could you confirm the width?"


def test_draft_a_new_chase_is_disabled_when_nothing_is_missing(make_store, open_page):
    app = open_order(open_page, one_order(make_store))

    assert app.button(key="draft_chase").disabled


def test_when_claude_cannot_draft_the_page_says_so(make_store, open_page, fake_claude):
    fake_claude.answers[DraftResult] = None  # an empty reply: Claude's answer can't be read
    store = one_order(make_store, items=[item(paint_colour="")])
    app = open_order(open_page, store)

    app.button(key="draft_chase").click().run()

    assert not app.exception
    assert "Claude couldn't write the draft" in warnings(app)
    assert store.read("Drafts") == []


def test_mark_as_sent_saves_the_edited_text(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")],
                      Drafts=[draft("D-00001", "HM-1001", "Which paint colour?", "2026-12-05 10:00")])
    app = open_order(open_page, store)

    app.text_area(key="draft_text_D-00001").input("Hi Jo, which paint colour would you like?")
    app.button(key="mark_sent").click().run()

    assert not app.exception
    [saved] = store.read("Drafts")
    assert (saved["state"], saved["body"]) == ("sent", "Hi Jo, which paint colour would you like?")
    assert "Last chase marked as sent" in all_text(app)


def test_discard_marks_the_draft_discarded(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")],
                      Drafts=[draft("D-00001", "HM-1001", "Which paint colour?", "2026-12-05 10:00")])
    app = open_order(open_page, store)

    app.button(key="discard_draft").click().run()

    assert not app.exception
    assert store.read("Drafts")[0]["state"] == "discarded"


def test_mark_as_sent_refuses_when_the_draft_changed_in_the_sheet(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")],
                      Drafts=[draft("D-00001", "HM-1001", "Which paint colour?", "2026-12-05 10:00")])
    app = open_order(open_page, store)
    store.update("Drafts", {"draft_id": "D-00001"}, {"state": "discarded"})  # a colleague discarded it meanwhile

    app.button(key="mark_sent").click().run()

    assert not app.exception
    assert CHANGED in warnings(app)
    assert store.read("Drafts")[0]["state"] == "discarded"


def test_copy_shows_the_draft_ready_to_copy(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")],
                      Drafts=[draft("D-00001", "HM-1001", "Which paint colour?", "2026-12-05 10:00")])
    app = open_order(open_page, store)

    app.button(key="copy_draft").click().run()

    assert [code.value for code in app.code] == ["Which paint colour?"]


# --- Timeline and Ask ---------------------------------------------------------------------------

def test_timeline_merges_messages_and_approved_changes_newest_first(make_store, open_page):
    store = one_order(make_store, Inbox=MESSAGES, SpecChanges=[CHANGE])
    app = open_order(open_page, store)

    captions = [caption.value for caption in app.caption]
    change = captions.index("2026-12-05 19:00 · Approved by Sam")
    whatsapp = captions.index("2026-12-05 18:30 · WhatsApp · M-00002")
    email = captions.index("2026-12-02 09:00 · Email · M-00001")
    assert change < whatsapp < email
    text = all_text(app)
    assert "Item 1 paint colour: blank → Lamp Black" in text
    assert "Jo Fletcher\nLamp Black please!" in text


def test_ask_shows_the_answer_and_the_messages_it_came_from(make_store, open_page, fake_claude):
    fake_claude.answers[AskAnswer] = AskAnswer(answer="They chose Lamp Black.", message_ids=["M-00002"],
                                               found_in_data=True)
    store = one_order(make_store, Inbox=MESSAGES, SpecChanges=[CHANGE])
    app = open_order(open_page, store)

    app.text_input(key="question_HM-1001").input("Which colour did they pick?")
    app.button(key="ask").click().run()

    assert not app.exception
    text = all_text(app)
    assert "They chose Lamp Black." in text
    assert "From message M-00002 · 2026-12-05 18:30 · WhatsApp" in text
    asked = fake_claude.calls[-1]["messages"][0]["content"]
    assert "Which colour did they pick?" in asked and "M-00001" in asked  # Claude saw the order's messages


def test_ask_says_so_when_the_answer_is_not_in_the_messages(make_store, open_page, fake_claude):
    fake_claude.answers[AskAnswer] = AskAnswer(answer="Probably next week.", message_ids=[], found_in_data=False)
    app = open_order(open_page, one_order(make_store, Inbox=MESSAGES))

    app.text_input(key="question_HM-1001").input("When will it be delivered?")
    app.button(key="ask").click().run()

    text = all_text(app)
    assert "I couldn't find that in this order's messages." in text
    assert "Probably next week." not in text


def test_ask_when_claude_fails_shows_a_plain_message(make_store, open_page, fake_claude):
    fake_claude.answers[AskAnswer] = None  # an empty reply: Claude's answer can't be read
    app = open_order(open_page, one_order(make_store, Inbox=MESSAGES))

    app.text_input(key="question_HM-1001").input("Which colour?")
    app.button(key="ask").click().run()

    assert not app.exception
    assert "Claude couldn't answer just now" in warnings(app)


def test_ask_with_no_question_asks_for_one_and_does_not_call_claude(make_store, open_page, fake_claude):
    app = open_order(open_page, one_order(make_store, Inbox=MESSAGES))

    app.button(key="ask").click().run()

    assert "Type a question first." in warnings(app)
    assert fake_claude.calls == []


# --- Safety -------------------------------------------------------------------------------------

def test_opening_and_using_the_page_writes_nothing_to_the_sheet(make_store, open_page):
    store = one_order(make_store, items=[item(paint_colour="")], Inbox=MESSAGES, SpecChanges=[CHANGE],
                      Drafts=[draft("D-00001", "HM-1001", "Which paint colour?", "2026-12-05 10:00")])
    before = store.path.read_bytes()

    app = open_order(open_page, store)
    app.text_input(key="search").input("jo").run()
    app.selectbox(key="status_filter").select("Paid").run()
    app.run()

    assert not app.exception
    assert store.path.read_bytes() == before


def test_customer_text_is_shown_as_plain_text_never_markdown_or_html(make_store, open_page, fake_claude):
    attack = "<script>alert(1)</script> <img src=x onerror=alert(1)> **bold** [link](http://evil.example)"
    fake_claude.answers[AskAnswer] = AskAnswer(answer=attack, message_ids=["M-00001"], found_in_data=True)
    message = {**MESSAGES[0], "body": attack, "sender_name": "<b>Mallory</b>"}
    store = one_order(make_store, Customers=[{**JO, "name": "**Jo** <img src=x onerror=alert(1)>"}],
                      Inbox=[message], SpecChanges=[{**CHANGE, "quote": attack}],
                      Drafts=[draft("D-00001", "HM-1001", attack, "2026-12-05 10:00")])
    app = open_order(open_page, store)
    app.text_input(key="question_HM-1001").input("<script>alert(2)</script>")
    app.button(key="ask").click().run()

    assert not app.exception
    shown_as_text = "\n".join(element.value for element in [*app.text, *app.code, *app.text_area])
    assert attack in shown_as_text  # exactly as the customer wrote it
    assert "**Jo** <img src=x onerror=alert(1)>" in shown_as_text
    markdown = "\n".join(element.value for element in [*app.markdown, *app.caption, *app.title, *app.header,
                                                        *app.subheader, *app.warning, *app.info, *app.error])
    for piece in ["<script>", "onerror", "**bold**", "evil.example", "Mallory", "**Jo**"]:
        assert piece not in markdown, piece
