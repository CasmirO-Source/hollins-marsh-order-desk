from orderdesk.ai.client import set_client
from orderdesk.ai.extract import extract_spec
from orderdesk.ai.prompts import EXTRACT_SYSTEM
from orderdesk.ai.schemas import ExtractResult
from orderdesk.rules.catalogue import Catalogue
from tests.ai.fake_client import FakeClient, make_response

CATALOGUE = Catalogue.from_rows([
    {"category": "product", "name": "Vanity Unit", "code": "V6", "price_ex_vat": 900, "weight_kg": 30, "width_band_max_mm": 600, "notes": ""},
    {"category": "paint", "name": "Hague Blue", "code": "P2", "price_ex_vat": 0, "weight_kg": 0, "width_band_max_mm": "", "notes": ""},
])
ORDER = {"order_id": "HM-1001", "customer_id": "C-0001", "status": "Spec in progress", "project_name": "Ensuite"}
ITEMS = [{"order_id": "HM-1001", "item_no": 1, "product": "Vanity Unit", "width_mm": 600, "paint_colour": ""}]
NEW = {"message_id": "M-00002", "received_at": "2026-12-16 09:00", "channel": "whatsapp", "body": "Hague Blue please"}
EARLIER = {"message_id": "M-00001", "received_at": "2026-12-10 12:00", "channel": "whatsapp", "body": "Thinking about colours"}

EMPTY = ExtractResult(summary="Paint chosen", findings=[], new_items=[], customer_questions=[],
                      urgent=False, urgent_reason=None, contact=None)


def use_fake() -> FakeClient:
    fake = FakeClient(make_response(EMPTY))
    set_client(fake)
    return fake


def test_extract_passes_catalogue_and_order():
    fake = use_fake()
    result = extract_spec(NEW, ORDER, ITEMS, [EARLIER], CATALOGUE)
    assert result == EMPTY
    sent = fake.calls[0]
    assert sent["system"][0]["text"] == EXTRACT_SYSTEM
    assert sent["output_config"] == {"effort": "medium"}
    prompt = sent["messages"][0]["content"]
    assert "HM-1001" in prompt
    assert "Vanity Unit" in prompt and "Hague Blue" in prompt
    assert '<message id="M-00002"' in prompt
    assert '<message id="M-00001"' in prompt


def test_new_message_comes_after_the_earlier_ones():
    fake = use_fake()
    extract_spec(NEW, ORDER, ITEMS, [EARLIER], CATALOGUE)
    prompt = fake.calls[0]["messages"][0]["content"]
    assert prompt.index('id="M-00001"') < prompt.index('id="M-00002"')


def test_new_enquiry_has_no_order():
    fake = use_fake()
    extract_spec(NEW, None, [], [], CATALOGUE)
    prompt = fake.calls[0]["messages"][0]["content"]
    assert "new enquiry" in prompt.lower()
    assert "<order>" not in prompt
