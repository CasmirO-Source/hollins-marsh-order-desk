import pytest

from orderdesk.ai.client import AIError, set_client
from orderdesk.ai.draft import draft_chase
from orderdesk.ai.prompts import DRAFT_SYSTEM
from orderdesk.ai.schemas import DraftResult
from orderdesk.rules.catalogue import Catalogue
from tests.ai.fake_client import FakeClient, make_response

CATALOGUE = Catalogue.from_rows([
    {"category": "paint", "name": "Hague Blue", "code": "P2", "price_ex_vat": 0, "weight_kg": 0, "width_band_max_mm": "", "notes": ""},
    {"category": "paint", "name": "Chalk White", "code": "P1", "price_ex_vat": 0, "weight_kg": 0, "width_band_max_mm": "", "notes": ""},
    {"category": "basin", "name": "Oval Basin", "code": "B1", "price_ex_vat": 100, "weight_kg": 5, "width_band_max_mm": "", "notes": ""},
])
ORDER = {"order_id": "HM-1001", "customer_id": "C-0001", "status": "Awaiting customer", "project_name": "Ensuite"}
CUSTOMER = {"customer_id": "C-0001", "name": "Jo Fletcher", "email": "jo@example.com", "phone": "07700900123"}
ITEMS = [{"order_id": "HM-1001", "item_no": 1, "product": "Vanity Unit", "paint_colour": "", "basin": "Oval Basin", "depth_mm": None}]
MISSING = {1: ["paint_colour", "depth_mm"]}


def draft(body: str = "Hi Jo", channel: str = "whatsapp", questions: list[str] | None = None) -> tuple[str, str]:
    """Run draft_chase against a fake; return (result, the user prompt sent)."""
    fake = FakeClient(make_response(DraftResult(body=body)))
    set_client(fake)
    result = draft_chase(ORDER, CUSTOMER, ITEMS, MISSING, questions or [], channel, [], CATALOGUE)
    assert fake.calls[0]["system"][0]["text"] == DRAFT_SYSTEM
    assert fake.calls[0]["output_config"] == {"effort": "low"}
    return result, fake.calls[0]["messages"][0]["content"]


def test_draft_returns_trimmed_body():
    result, _ = draft(body="\n  Hi Jo, which colour would you like?  \n")
    assert result == "Hi Jo, which colour would you like?"


@pytest.mark.parametrize("body", ["", "   \n "])
def test_draft_blank_raises(body):
    with pytest.raises(AIError):
        draft(body=body)


@pytest.mark.parametrize("channel", ["whatsapp", "instagram"])
def test_short_channels_state_the_word_limit(channel):
    _, prompt = draft(channel=channel)
    assert "under 80 words" in prompt


def test_email_asks_for_greeting_and_sign_off():
    _, prompt = draft(channel="email")
    assert "greeting" in prompt.lower()
    assert "Best wishes, The Hollins & Marsh team" in prompt
    assert "80 words" not in prompt


def test_lists_catalogue_options_only_for_missing_fields():
    _, prompt = draft()
    assert "Chalk White" in prompt and "Hague Blue" in prompt  # paint is missing
    assert "Oval Basin" in prompt  # it is on the order already...
    assert "basin options" not in prompt.lower()  # ...but its options are not listed
    assert "depth_mm" in prompt


def test_customer_questions_are_included_and_escaped():
    _, prompt = draft(questions=["Could it be <b>green</b>?"])
    assert "Could it be &lt;b&gt;green&lt;/b&gt;?" in prompt


def test_only_the_customer_name_is_sent():
    _, prompt = draft()
    assert "Jo Fletcher" in prompt
    assert "jo@example.com" not in prompt and "07700900123" not in prompt


def test_a_reply_goes_to_whoever_wrote_the_latest_message():
    """Rob writes about Jo's order: the draft must answer Rob, not open with "Hi Jo"."""
    fake = FakeClient(make_response(DraftResult(body="Hi Rob")))
    set_client(fake)
    draft_chase(ORDER, CUSTOMER, ITEMS, MISSING, [], "whatsapp", [], CATALOGUE, reply_to="Rob <Fletcher>")
    prompt = fake.calls[0]["messages"][0]["content"]
    assert "The latest message is from Rob &lt;Fletcher&gt;, not the customer: reply to them." in prompt


@pytest.mark.parametrize("reply_to", ["", "Jo Fletcher", " jo fletcher "])
def test_no_reply_to_line_when_the_customer_wrote_it(reply_to):
    fake = FakeClient(make_response(DraftResult(body="Hi Jo")))
    set_client(fake)
    draft_chase(ORDER, CUSTOMER, ITEMS, MISSING, [], "whatsapp", [], CATALOGUE, reply_to=reply_to)
    assert "not the customer" not in fake.calls[0]["messages"][0]["content"]
