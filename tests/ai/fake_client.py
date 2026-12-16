"""A pretend Claude client for tests: records the call, returns what we queued.

It copies only the shape of the real SDK (client.beta.messages.parse), so
tests never touch the network.
"""

from types import SimpleNamespace


def make_response(parsed_output=None, stop_reason="end_turn", model="claude-opus-5-5",
                  input_tokens=100, output_tokens=50, cache_read=0, cache_creation=0):
    """Build an object shaped like the SDK's parsed response."""
    usage = SimpleNamespace(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_input_tokens=cache_read,
        cache_creation_input_tokens=cache_creation,
    )
    return SimpleNamespace(parsed_output=parsed_output, stop_reason=stop_reason, usage=usage, model=model)


class _FakeMessages:
    def __init__(self, owner: "FakeClient") -> None:
        self._owner = owner

    def parse(self, **kwargs):
        self._owner.calls.append(kwargs)
        item = self._owner.queue.pop(0)
        if isinstance(item, Exception):
            raise item  # lets a test simulate an SDK error
        return item


class FakeClient:
    def __init__(self, *responses) -> None:
        self.queue = list(responses)
        self.calls: list[dict] = []
        self.beta = SimpleNamespace(messages=_FakeMessages(self))
