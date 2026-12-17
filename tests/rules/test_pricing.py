from decimal import Decimal

import pytest

from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.pricing import (
    IncompleteSpec, NeedsBespokePrice, Quote, QuoteMismatch,
    build_quote, check_invoice_allowed, item_lines, vat_on, width_band,
)


def _row(category, name, code, price, band=None):
    return {"category": category, "name": name, "code": code, "price_ex_vat": price,
            "weight_kg": 10, "width_band_max_mm": band, "notes": ""}


@pytest.fixture
def cat():
    """A tiny hand-made catalogue so these tests don't depend on the seed prices."""
    return Catalogue.from_rows([
        _row("product", "Vanity unit", "VU-1200", 1000, 1200),
        _row("product", "Vanity unit", "VU-1500", 1300, 1500),
        _row("paint", "Hague Green", "PA-HG", 120),
        _row("paint", "Pure White", "PA-PW", 0),
        _row("stone", "Carrara", "ST-CA", 400),
        _row("basin", "Oval", "BA-OV", 220),
        _row("taps", "Bridge", "TA-BR", 95),
        _row("waste", "Pop-up", "WA-PU", 30),
        _row("handles", "Brass bar", "HA-BB", 45),
        _row("service", "Delivery", "SV-DEL", 130),
        _row("service", "Fitting", "SV-FIT", 350),
    ])


def make_item(**changes):
    item = {"order_id": "HM-1001", "item_no": 1, "product": "Vanity unit", "width_mm": 1000,
            "depth_mm": 450, "height_mm": 850, "paint_colour": "Hague Green", "stone_top": "Carrara",
            "basin": "Oval", "taps": "Bridge", "waste": "Pop-up", "handles": ""}
    item.update(changes)
    return item


def test_width_bands():
    assert width_band(1) == 600
    assert width_band(600) == 600
    assert width_band(601) == 900
    assert width_band(1200) == 1200
    assert width_band(1800) == 1800
    assert width_band(1801) is None


def test_item_lines_product_then_priced_options(cat):
    lines = item_lines(make_item(), cat)
    assert [line.description for line in lines][0] == "Vanity unit 1200 (1000 mm)"
    assert [line.amount_ex_vat for line in lines] == [
        Decimal("1000"), Decimal("120"), Decimal("400"), Decimal("220"), Decimal("95"), Decimal("30")]
    assert all(line.item_no == 1 for line in lines)


def test_zero_price_and_blank_handles_make_no_line(cat):
    lines = item_lines(make_item(paint_colour="pure white"), cat)  # £0 paint, blank handles
    assert len(lines) == 5
    assert not any("Pure White" in line.description for line in lines)


def test_priced_handles_make_a_line(cat):
    lines = item_lines(make_item(handles="Brass bar"), cat)
    assert lines[-1].amount_ex_vat == Decimal("45")


def test_option_not_in_catalogue_is_loud(cat):
    with pytest.raises(ValueError, match="Item 1.*basin"):
        item_lines(make_item(basin="Bowl of soup"), cat)


def test_misspelt_product_is_bad_data_not_bespoke(cat):
    with pytest.raises(ValueError, match="Item 1.*product 'Vanty unit'"):
        item_lines(make_item(product="Vanty unit"), cat)


def test_item_lines_incomplete_item_raises(cat):
    with pytest.raises(IncompleteSpec) as caught:
        item_lines(make_item(basin="", taps=""), cat)
    assert caught.value.missing == {1: ["basin", "taps"]}


def test_item_lines_too_wide_needs_bespoke_price(cat):
    with pytest.raises(NeedsBespokePrice) as caught:
        item_lines(make_item(width_mm=1900), cat)
    assert caught.value.item_no == 1


def test_build_quote_exact_money(cat):
    quote = build_quote({"fitting": "no"}, [make_item()], [], cat)
    assert quote.net == Decimal("1995.00")
    assert quote.vat == Decimal("399.00")
    assert quote.total == Decimal("2394.00")
    assert quote.lines[-1].description == "Delivery"
    assert quote.lines[-1].item_no is None


def test_build_quote_fitting_when_yes(cat):
    quote = build_quote({"fitting": "yes"}, [make_item()], [], cat)
    assert [line.description for line in quote.lines][-2:] == ["Delivery", "Fitting"]
    assert quote.net == Decimal("2345.00")


def test_build_quote_adjustment_with_reason(cat):
    adjustment = {"description": "Goodwill discount", "amount_ex_vat": -150.0, "reason": "late"}
    quote = build_quote({"fitting": "no"}, [make_item()], [adjustment], cat)
    assert quote.lines[-1].description == "Goodwill discount (late)"
    assert quote.lines[-1].amount_ex_vat == Decimal("-150.0")
    assert quote.net == Decimal("1845.00")
    assert quote.total == Decimal("2214.00")


def test_adjustment_without_reason_has_plain_description(cat):
    adjustment = {"description": "Extra trim", "amount_ex_vat": "20.50", "reason": ""}
    quote = build_quote({"fitting": "no"}, [make_item()], [adjustment], cat)
    assert quote.lines[-1].description == "Extra trim"
    assert quote.lines[-1].amount_ex_vat == Decimal("20.50")


def test_build_quote_lists_every_items_missing_fields(cat):
    items = [make_item(basin="", taps=""), make_item(item_no=2), make_item(item_no=3, waste="")]
    with pytest.raises(IncompleteSpec) as caught:
        build_quote({"fitting": "no"}, items, [], cat)
    assert caught.value.missing == {1: ["basin", "taps"], 3: ["waste"]}


def test_build_quote_bespoke_width(cat):
    with pytest.raises(NeedsBespokePrice) as caught:
        build_quote({"fitting": "no"}, [make_item(width_mm=1900)], [], cat)
    assert caught.value.item_no == 1


def test_vat_rounds_half_up_once_on_net():
    assert vat_on(Decimal("0.125")) == Decimal("0.03")  # 0.025 rounds up, not to even
    assert vat_on(Decimal("1995.00")) == Decimal("399.00")


def test_net_is_rounded_half_up_before_vat(cat):
    adjustment = {"description": "Odd", "amount_ex_vat": "0.005", "reason": ""}
    quote = build_quote({"fitting": "no"}, [make_item()], [adjustment], cat)
    assert quote.net == Decimal("1995.01")
    assert quote.total == quote.net + quote.vat


def _quote(total: str) -> Quote:
    return Quote(lines=[], net=Decimal("0"), vat=Decimal("0"), total=Decimal(total))


def test_mismatch_when_sheet_total_far_off():
    with pytest.raises(QuoteMismatch) as caught:
        check_invoice_allowed({"quote_total_inc_vat": 2500.00}, _quote("2394.00"))
    assert caught.value.sheet_total == Decimal("2500.0")
    assert caught.value.calculated_total == Decimal("2394.00")


def test_no_mismatch_within_a_pound():
    check_invoice_allowed({"quote_total_inc_vat": 2394.80}, _quote("2394.00"))
    check_invoice_allowed({"quote_total_inc_vat": 2395.00}, _quote("2394.00"))  # exactly £1.00 is allowed


def test_just_over_a_pound_is_a_mismatch():
    with pytest.raises(QuoteMismatch):
        check_invoice_allowed({"quote_total_inc_vat": 2395.01}, _quote("2394.00"))


@pytest.mark.parametrize("blank", [None, ""])
def test_blank_sheet_total_is_allowed(blank):
    check_invoice_allowed({"quote_total_inc_vat": blank}, _quote("2394.00"))


def _wall_unit_catalogue(cat):
    return Catalogue(cat.entries + Catalogue.from_rows([_row("product", "Wall unit", "WU-900", 520, 900)]).entries)


def test_wall_unit_with_no_basin_fields_is_priced(cat):
    wall_cat = _wall_unit_catalogue(cat)
    item = make_item(product="Wall unit", width_mm=800, depth_mm=250, height_mm=600,
                     stone_top="", basin="", taps="", waste="")
    lines = item_lines(item, wall_cat)
    assert [line.amount_ex_vat for line in lines] == [Decimal("520"), Decimal("120")]  # unit + Hague Green
    quote = build_quote({"fitting": "no"}, [item], [], wall_cat)
    assert quote.net == Decimal("770.00")  # 520 + 120 + 130 delivery
    assert quote.total == Decimal("924.00")


def test_wall_unit_option_still_checked_against_catalogue(cat):
    item = make_item(product="Wall unit", width_mm=800, stone_top="", basin="Made-up basin", taps="", waste="")
    with pytest.raises(ValueError, match="basin"):
        item_lines(item, _wall_unit_catalogue(cat))


def test_vanity_unit_still_needs_its_basin_fields(cat):
    with pytest.raises(IncompleteSpec) as error:
        build_quote({"fitting": "no"}, [make_item(stone_top="", basin="", taps="", waste="")], [], cat)
    assert error.value.missing == {1: ["stone_top", "basin", "taps", "waste"]}


def test_mirror_cabinet_with_no_basin_fields_is_priced(cat):
    mirror_cat = Catalogue(cat.entries + Catalogue.from_rows([_row("product", "Mirror cabinet", "MC-600", 290, 600)]).entries)
    item = make_item(product="Mirror cabinet", width_mm=600, depth_mm=200, height_mm=700, paint_colour="Pure White",
                     stone_top="", basin="", taps="", waste="")
    assert [line.amount_ex_vat for line in item_lines(item, mirror_cat)] == [Decimal("290")]
    assert build_quote({"fitting": "no"}, [item], [], mirror_cat).total == Decimal("504.00")  # (290 + 130) x 1.2
