import anthropic
import httpx2 as httpx  # the installed SDK uses httpx2
import pytest
from pydantic import BaseModel, ValidationError

from orderdesk.ai import client
from orderdesk.ai.client import AIError, AIRefused, call_structured, set_client
from tests.ai.fake_client import FakeClient, make_response


class Tiny(BaseModel):
    word: str


@pytest.fixture(autouse=True)
def clean_state():
    client.USAGE.clear()
    yield
    set_client(None)
    client.USAGE.clear()


def _request() -> httpx.Request:
    return httpx.Request("POST", "https://api.anthropic.com/v1/messages")


def test_call_sends_model_cache_and_effort():
    fake = FakeClient(make_response(Tiny(word="hi")))
    set_client(fake)
    result = call_structured("SYSTEM", "USER", Tiny, "low")
    assert result == Tiny(word="hi")
    sent = fake.calls[0]
    assert sent["model"] == "claude-opus-5-5"
    assert sent["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert sent["system"][0]["text"] == "SYSTEM"
    assert sent["messages"] == [{"role": "user", "content": "USER"}]
    assert sent["output_format"] is Tiny
    assert sent["output_config"] == {"effort": "low"}
    assert sent["fallbacks"] == "default"
    assert sent["betas"] == ["server-side-fallback-2026-07-01"]


def test_refusal_raises():
    set_client(FakeClient(make_response(None, stop_reason="refusal")))
    with pytest.raises(AIRefused):
        call_structured("s", "u", Tiny, "low")


def test_max_tokens_raises():
    set_client(FakeClient(make_response(None, stop_reason="max_tokens")))
    with pytest.raises(AIError, match="cut off"):
        call_structured("s", "u", Tiny, "low")


def test_missing_parsed_output_raises():
    set_client(FakeClient(make_response(None)))
    with pytest.raises(AIError):
        call_structured("s", "u", Tiny, "low")


def test_usage_recorded():
    set_client(FakeClient(make_response(Tiny(word="a"), input_tokens=10, output_tokens=5, cache_read=7, cache_creation=3)))
    call_structured("s", "u", Tiny, "low")
    assert client.USAGE == [{
        "input_tokens": 10, "output_tokens": 5,
        "cache_read_input_tokens": 7, "cache_creation_input_tokens": 3,
        "model": "claude-opus-5-5",
    }]


def test_estimated_cost_uses_documented_rates():
    client.USAGE.append({"input_tokens": 1_000_000, "output_tokens": 1_000_000,
                         "cache_read_input_tokens": 1_000_000, "cache_creation_input_tokens": 1_000_000,
                         "model": "claude-opus-5-5"})
    # (4 + 20 + 0.20 + 4 * 1.25) USD = 29.20 USD, at 0.79 GBP each
    assert client.estimated_cost_gbp() == pytest.approx(29.20 * 0.79)


def test_estimated_cost_empty_is_zero():
    assert client.estimated_cost_gbp() == 0.0


def test_authentication_error_is_readable():
    err = anthropic.AuthenticationError("no", response=httpx.Response(401, request=_request()), body=None)
    set_client(FakeClient(err))
    with pytest.raises(AIError, match="ant auth login"):
        call_structured("s", "u", Tiny, "low")


def test_connection_error_is_readable():
    set_client(FakeClient(anthropic.APIConnectionError(request=_request())))
    with pytest.raises(AIError, match="Can't reach Claude"):
        call_structured("s", "u", Tiny, "low")


def test_rate_limit_and_status_errors_name_the_status():
    rate = anthropic.RateLimitError("slow", response=httpx.Response(429, request=_request()), body=None)
    server = anthropic.APIStatusError("boom", response=httpx.Response(500, request=_request()), body=None)
    set_client(FakeClient(rate, server))
    with pytest.raises(AIError, match="429"):
        call_structured("s", "u", Tiny, "low")
    with pytest.raises(AIError, match="500"):
        call_structured("s", "u", Tiny, "low")


def test_get_client_without_set_client_builds_real_one(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    set_client(None)
    assert client.get_client() is not None


def test_no_credentials_gives_readable_error_without_network(monkeypatch, tmp_path):
    """The real SDK raises a TypeError when no key is set: it must become an AIError."""
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))  # no `ant auth login` profile here
    monkeypatch.setattr(client, "load_dotenv", lambda *a, **k: None)  # ignore any real .env
    set_client(None)
    with pytest.raises(AIError, match="ant auth login"):
        call_structured("s", "u", Tiny, "low")


def test_unrelated_type_error_is_not_hidden():
    set_client(FakeClient(TypeError("a real bug")))
    with pytest.raises(TypeError):
        call_structured("s", "u", Tiny, "low")


def test_malformed_output_becomes_ai_error():
    try:
        Tiny.model_validate({"word": 5})
    except ValidationError as error:
        set_client(FakeClient(error))
    with pytest.raises(AIError, match="could not be read"):
        call_structured("s", "u", Tiny, "low")


def test_other_sdk_errors_become_ai_error():
    set_client(FakeClient(anthropic.APIError("odd", request=_request(), body=None)))
    with pytest.raises(AIError):
        call_structured("s", "u", Tiny, "low")
