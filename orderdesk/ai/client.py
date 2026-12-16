"""The one place the app talks to Claude.

Every AI feature calls `call_structured`. Keeping it in one function means
caching, error messages and cost tracking are written once. No other module
imports `anthropic`.
"""

from typing import Literal, TypeVar

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

MODEL = "claude-opus-5-5"

T = TypeVar("T", bound=BaseModel)

# One entry per call, so the app can show what the AI cost.
USAGE: list[dict] = []

# Opus 5.5 list prices in US dollars per million tokens, and the exchange rate.
# These are for an estimate only; the real bill comes from Anthropic.
USD_PER_M_INPUT = 4.0
USD_PER_M_OUTPUT = 20.0
USD_PER_M_CACHE_READ = 0.20
CACHE_WRITE_MULTIPLIER = 1.25  # writing to the cache costs 1.25x normal input
GBP_PER_USD = 0.79

NO_CREDENTIALS = "Claude credentials missing: run 'ant auth login' or set ANTHROPIC_API_KEY in .env"

_client = None


class AIError(Exception):
    """Something went wrong talking to Claude. The message is safe to show a person."""


class AIRefused(AIError):
    """Claude declined to answer this message."""


def set_client(client) -> None:
    """Swap in a fake client for tests. Passing None goes back to the real one."""
    global _client
    _client = client


def get_client():
    """Build the real client the first time it is needed.

    Credentials come from `ant auth login` or ANTHROPIC_API_KEY (also read from .env).
    """
    global _client
    if _client is None:
        load_dotenv()
        _client = anthropic.Anthropic()
    return _client


def call_structured(system: str, user: str, output_model: type[T], effort: Literal["low", "medium", "high"]) -> T:
    """Ask Claude and get back a validated `output_model`, or raise AIError.

    The system prompt is marked cacheable, so repeated calls with the same
    system text are cheaper. We do not retry: the SDK already retries twice.
    """
    try:
        response = get_client().beta.messages.parse(
            model=MODEL,
            max_tokens=16000,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_format=output_model,
            output_config={"effort": effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as error:
        raise AIError(NO_CREDENTIALS) from error
    except anthropic.APIConnectionError as error:
        raise AIError("Can't reach Claude: check the internet connection") from error
    except anthropic.RateLimitError as error:
        raise AIError(f"Claude is busy (status {error.status_code}): try again in a minute") from error
    except anthropic.APIStatusError as error:
        raise AIError(f"Claude returned an error (status {error.status_code})") from error
    except anthropic.APIError as error:
        raise AIError("Claude could not be used just now: try again in a minute") from error
    except ValidationError as error:
        # e.g. the reply was cut off or malformed, so it did not fit the output model
        raise AIError("Claude's reply could not be read") from error
    except TypeError as error:
        # With no key at all the SDK fails here, not at start-up, with a TypeError.
        if "authentication" in str(error).lower():
            raise AIError(NO_CREDENTIALS) from error
        raise

    _record_usage(response)

    if response.stop_reason == "refusal":
        raise AIRefused("Claude declined to answer this message")
    if response.stop_reason == "max_tokens":
        raise AIError("reply was cut off")
    if response.parsed_output is None:
        raise AIError("Claude's reply could not be read")
    return response.parsed_output


def _record_usage(response) -> None:
    """Keep the token counts, and which model answered (a fallback may differ)."""
    usage = response.usage
    USAGE.append({
        "input_tokens": usage.input_tokens or 0,
        "output_tokens": usage.output_tokens or 0,
        "cache_read_input_tokens": usage.cache_read_input_tokens or 0,
        "cache_creation_input_tokens": usage.cache_creation_input_tokens or 0,
        "model": getattr(response, "model", None) or MODEL,
    })


def estimated_cost_gbp() -> float:
    """ESTIMATE of the cost so far in pounds, from the recorded token counts.

    Uses Opus 5.5 list prices for every call, even if a fallback model answered,
    so treat it as a rough guide, not a bill.
    """
    usd = 0.0
    for call in USAGE:
        usd += call["input_tokens"] / 1_000_000 * USD_PER_M_INPUT
        usd += call["output_tokens"] / 1_000_000 * USD_PER_M_OUTPUT
        usd += call["cache_read_input_tokens"] / 1_000_000 * USD_PER_M_CACHE_READ
        usd += call["cache_creation_input_tokens"] / 1_000_000 * USD_PER_M_INPUT * CACHE_WRITE_MULTIPLIER
    return usd * GBP_PER_USD
