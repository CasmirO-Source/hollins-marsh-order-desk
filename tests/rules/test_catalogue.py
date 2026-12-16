from decimal import Decimal

import pytest

from orderdesk.rules.catalogue import Catalogue
from orderdesk.schema import TABS
from orderdesk.seed.catalogue import CATALOGUE_ROWS


@pytest.fixture
def cat():
    return Catalogue.from_rows(CATALOGUE_ROWS)


def test_seed_rows_use_the_sheet_columns():
    for row in CATALOGUE_ROWS:
        assert set(row) == set(TABS["Catalogue"])


def test_seed_codes_are_unique_and_categories_known():
    codes = [r["code"] for r in CATALOGUE_ROWS]
    assert len(codes) == len(set(codes))
    assert {r["category"] for r in CATALOGUE_ROWS} == {"product", "paint", "stone", "basin", "taps", "waste", "handles", "service"}


def test_seed_sizes():
    count = lambda c: len([r for r in CATALOGUE_ROWS if r["category"] == c])
    assert count("product") == 20
    assert count("paint") >= 18 and count("stone") >= 9 and count("basin") >= 7
    assert count("taps") >= 7 and count("waste") == 5 and count("handles") == 4


def test_find_ignores_case_and_extra_spaces(cat):
    assert cat.find("paint", "hague  green").name == "Hague Green"
    assert cat.find("paint", "  HAGUE GREEN ").name == "Hague Green"


def test_find_matches_code_and_misses(cat):
    assert cat.find("product", "vu-900").code == "VU-900"
    assert cat.find("paint", "Farrow Blue") is None
    assert cat.find("paint", "") is None


def test_find_product_returns_first_band(cat):
    assert cat.find("product", "vanity unit").code == "VU-600"


def test_price_is_decimal(cat):
    assert cat.find("paint", "Hague Green").price_ex_vat == Decimal("120")
    assert cat.find("paint", "Chalk White").price_ex_vat == Decimal("0")
    assert isinstance(cat.find("paint", "Chalk White").price_ex_vat, Decimal)


def test_options_unique_in_order(cat):
    products = cat.options("product")
    assert products == ["Vanity unit", "Tall cabinet", "Wall unit", "Mirror cabinet"]
    assert "Hague Green" in cat.options("paint")


def test_product_band_picks_smallest_band_that_fits(cat):
    assert cat.product_band("Vanity unit", 1000).code == "VU-1200"
    assert cat.product_band("Vanity unit", 600).code == "VU-600"
    assert cat.product_band("Vanity unit", 1800).code == "VU-1800"
    assert cat.product_band("Vanity unit", 1900) is None
    assert cat.product_band("Sofa", 600) is None


def test_services(cat):
    assert cat.service("Delivery").price_ex_vat == Decimal("95")
    assert cat.service("fitting").price_ex_vat == Decimal("350")
    with pytest.raises(KeyError):
        cat.service("Moonwalk")


def test_vanity_prices_in_range(cat):
    prices = [cat.product_band("Vanity unit", w).price_ex_vat for w in (600, 900, 1200, 1500, 1800)]
    assert prices == sorted(prices)
    assert Decimal("950") <= prices[0] and prices[-1] <= Decimal("2600")
