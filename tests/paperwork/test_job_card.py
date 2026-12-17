import re

from orderdesk.paperwork.job_card import job_card_pdf
from orderdesk.paperwork.pdf import safe_text

ORDER = {"order_id": "HM-1001", "delivery_postcode": "KT1 2AB", "target_delivery_week": "2027-01-11", "notes": ""}
CUSTOMER = {"name": "Hannah Whitlock"}
FULL_ITEM = {"order_id": "HM-1001", "item_no": 1, "product": "Vanity unit", "width_mm": 1000,
             "depth_mm": 450, "height_mm": 850, "paint_colour": "Hague Green", "stone_top": "Carrara",
             "basin": "Oval", "taps": "Bridge", "waste": "Pop-up", "handles": "", "notes": "Left-hand door"}


def test_job_card_is_a_pdf_with_order_number_and_no_prices():
    pdf = job_card_pdf(ORDER, CUSTOMER, [FULL_ITEM])
    assert pdf.startswith(b"%PDF")
    assert b"HM-1001" in pdf and b"Whitlock" in pdf and b"Hague Green" in pdf
    assert b"NOT READY" not in pdf
    assert b"\xa3" not in pdf  # no pound sign: job cards carry no prices


def test_incomplete_item_gets_not_ready_banner():
    item = dict(FULL_ITEM, basin="", taps="")
    pdf = job_card_pdf(ORDER, CUSTOMER, [item])
    assert b"NOT READY" in pdf
    assert b"basin" in pdf and b"taps" in pdf


def test_awkward_characters_in_notes_do_not_crash():
    item = dict(FULL_ITEM, notes="Customer’s door — soft-close \U0001F60A")
    assert job_card_pdf(ORDER, CUSTOMER, [item]).startswith(b"%PDF")


def test_safe_text_swaps_non_latin1_characters():
    assert safe_text("Customer’s door — soft-close \U0001F60A") == "Customer's door - soft-close"
    assert safe_text("£50") == "£50"  # the pound sign is latin-1 and is kept


def _pages(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b(?!s)", pdf))


def test_mirror_cabinet_with_blank_basin_fields_is_ready():
    cabinet = dict(FULL_ITEM, product="Mirror cabinet", stone_top="", basin="", taps="", waste="")
    assert b"NOT READY" not in job_card_pdf(ORDER, CUSTOMER, [cabinet])


def test_long_note_wraps_and_runs_to_a_second_page():
    note = " ".join(f"word{n}" for n in range(300)) + " ENDOFNOTE"
    pdf = job_card_pdf(ORDER, CUSTOMER, [dict(FULL_ITEM, notes=note)])
    assert b"ENDOFNOTE" in pdf
    assert _pages(pdf) > 1


def test_unbroken_200_character_word_does_not_crash():
    pdf = job_card_pdf(ORDER, CUSTOMER, [dict(FULL_ITEM, notes="y" * 200 + "TAIL")])
    assert pdf.startswith(b"%PDF") and b"TAIL" in pdf
