import pytest

from orderdesk.ai import client


@pytest.fixture(autouse=True)
def reset_ai_client():
    """Each test installs its own FakeClient; put things back afterwards."""
    yield
    client.set_client(None)
    client.USAGE.clear()
