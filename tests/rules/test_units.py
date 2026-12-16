import pytest

from orderdesk.rules.units import to_mm


@pytest.mark.parametrize("text, expected", [
    ("60cm", 600), ("60 cm", 600), ("24 inches", 610), ('24"', 610), ("24 in", 610),
    ("1.2m", 1200), ("600", 600), ("600mm", 600), ("60", 600), ("120 wide", 1200),
    ("600 wide", 600), ("1200 wide", 1200), ("2ft", 610), ("45 deep", 450), ("  75 CM ", 750),
    ("24”", 610),  # curly closing quote, as typed on a phone
])
def test_loose_measurements_convert(text, expected):
    assert to_mm(text) == expected


@pytest.mark.parametrize("text", ["600 x 450", "wide", "", "   ", "about 60", "0", "-5cm", None])
def test_unreadable_measurements_are_none(text):
    assert to_mm(text) is None


def test_numbers_are_accepted():
    assert to_mm(600) == 600
    assert to_mm(60) == 600
    assert to_mm(1.2) == 12  # bare 1.2 is below 100 so read as cm; the range check then rejects 12 mm
