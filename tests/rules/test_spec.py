import pytest

from orderdesk.rules.catalogue import Catalogue
from orderdesk.rules.spec import check_value, field_states, missing_fields, quote_in_message
from orderdesk.seed.catalogue import CATALOGUE_ROWS


@pytest.fixture
def cat():
    return Catalogue.from_rows(CATALOGUE_ROWS)


def test_unknown_paint_is_flagged_not_guessed(cat):
    result = check_value(cat, "paint_colour", "Farrow Blue")
    assert result.status == "not_in_catalogue"
    assert result.value is None


def test_known_paint_value_becomes_catalogue_name(cat):
    result = check_value(cat, "paint_colour", "hague green")
    assert (result.status, result.value) == ("ok", "Hague Green")


def test_width_converts_and_ok(cat):
    result = check_value(cat, "width_mm", "60cm")
    assert (result.status, result.value, result.note) == ("ok", 600, "")


def test_wide_vanity_needs_bespoke_price(cat):
    result = check_value(cat, "width_mm", "2m")
    assert (result.status, result.value) == ("ok", 2000)
    assert result.note == "needs a bespoke price"


def test_out_of_range_dimensions(cat):
    assert check_value(cat, "depth_mm", "90cm").status == "out_of_range"
    assert check_value(cat, "width_mm", "2.5m").status == "out_of_range"
    assert check_value(cat, "height_mm", "10cm").status == "out_of_range"
    assert check_value(cat, "height_mm", "2000").status == "ok"


def test_unreadable_dimension(cat):
    result = check_value(cat, "width_mm", "600 x 450")
    assert (result.status, result.value) == ("unreadable", None)


def test_unknown_field_is_a_programming_error(cat):
    with pytest.raises(ValueError):
        check_value(cat, "colour_of_sky", "blue")


def test_quote_in_message():
    assert quote_in_message("go with the Hague Green", "Hi! Let’s go with the hague green please")
    assert quote_in_message("let's  go", "Let’s\n go ahead")
    assert quote_in_message("hague green.", "I like hague green, thanks")
    assert not quote_in_message("brass taps", "chrome taps please")
    assert not quote_in_message("", "anything")
    assert not quote_in_message("   ", "anything")


def test_missing_fields_in_order():
    item = {"product": "Vanity unit", "width_mm": 600, "depth_mm": "", "height_mm": None, "paint_colour": "  "}
    assert missing_fields(item) == ["depth_mm", "height_mm", "paint_colour", "stone_top", "basin", "taps", "waste"]
    assert "handles" not in missing_fields({})


def test_field_states():
    item = {"product": "Vanity unit", "width_mm": 600, "paint_colour": ""}
    states = field_states(item, [{"field": "paint_colour"}, {"field": "taps"}])
    assert states["product"] == "confirmed"
    assert states["paint_colour"] == "pending"
    assert states["taps"] == "pending"
    assert states["depth_mm"] == "missing"
    assert states["handles"] == "confirmed"  # blank handles means standard


def test_missing_fields_depend_on_the_product():
    sizes = {"width_mm": 600, "depth_mm": 200, "height_mm": 700, "paint_colour": "Chalk White"}
    assert missing_fields({"product": "Mirror cabinet", **sizes}) == []
    assert missing_fields({"product": "Vanity unit", **sizes}) == ["stone_top", "basin", "taps", "waste"]
    assert missing_fields({"product": "", **sizes}) == ["product", "stone_top", "basin", "taps", "waste"]


def test_field_states_blank_basin_fields_on_a_mirror_cabinet_are_not_missing():
    item = {"product": "Mirror cabinet", "width_mm": 600, "depth_mm": 200, "height_mm": 700, "paint_colour": ""}
    states = field_states(item, [])
    assert states["basin"] == "confirmed"  # nothing to decide for this product
    assert states["paint_colour"] == "missing"
