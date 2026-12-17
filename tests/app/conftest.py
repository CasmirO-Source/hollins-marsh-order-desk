"""Shared set-up for the page tests: demo workbooks on disk and a pretend Claude.

The pages run inside Streamlit's AppTest, in this same process, so the fake
Claude client installed here is the one the pages use. Nothing touches the network.
"""

import random
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

from orderdesk.ai import client
from orderdesk.ai.schemas import DraftResult, ExtractResult, FieldFinding, MatchResult
from orderdesk.pipeline import process_message
from orderdesk.seed.generate import build_seed
from orderdesk.store import LocalStore
from tests.ai.fake_client import make_response

APP_DIR = Path(__file__).resolve().parents[2] / "app"
sys.path.insert(0, str(APP_DIR))  # so the tests can import app/common.py, as the pages do

FEW = 6  # how many live messages the "processed" workbook has read (all 30 takes ~25 s)

# One fixed answer per kind of question. Unknown senders come back "unsure"
# (so a person must pick the order); known senders' messages give one paint colour.
MATCH = MatchResult(decision="unsure", order_id=None, customer_id=None, confidence="low",
                    reason="More than one open order could fit")
EXTRACT = ExtractResult(
    summary="Paint chosen",
    findings=[FieldFinding(item_no=1, new_item_ref=None, field="paint_colour", value="Hague Green",
                           quote="Hague Green", confidence="high", change_of_mind=False)],
    new_items=[], customer_questions=[], urgent=False, urgent_reason=None, contact=None,
)
DRAFT = DraftResult(body="Thanks! Could you confirm the width?")

# An urgent message that changes no field: what the pipeline gets for a complaint or a deadline.
URGENT_EXTRACT = ExtractResult(summary="Fitter booked, unit not here", findings=[], new_items=[], customer_questions=[],
                               urgent=True, urgent_reason="Fitter booked for Friday and the unit hasn't arrived",
                               contact=None)


def urgent_order_store(make_store) -> LocalStore:
    """One customer with one open order (item 1 still needs its width), and one new message from them."""
    return make_store(
        Customers=[{"customer_id": "C-0001", "name": "Jo Fletcher", "email": "jo@example.com"}],
        Orders=[{"order_id": "HM-1001", "customer_id": "C-0001", "created": "2026-12-01", "status": "Spec in progress"}],
        OrderItems=[{"order_id": "HM-1001", "item_no": 1, "product": "Vanity unit", "depth_mm": 450, "height_mm": 850,
                     "paint_colour": "Hague Green", "stone_top": "Carrara", "basin": "Oval", "taps": "Mono", "waste": "Click"}],
        Inbox=[{"message_id": "M-00001", "received_at": "2026-12-16 08:00", "channel": "email", "sender": "jo@example.com",
                "sender_name": "Jo Fletcher", "body": "Our fitter is booked for Friday and nothing has arrived!",
                "processed": "no"}],
    )


class SameAnswerClient:
    """A pretend Claude that gives the same answer every time it is asked a given kind of question.

    Why not tests/ai/FakeClient: that one answers from a queue, and how many
    match, extract and draft calls 30 messages make (and in what order) depends
    on the seed data. Keying the answer by the output shape asked for avoids that.
    """

    def __init__(self) -> None:
        self.answers = {MatchResult: MATCH, ExtractResult: EXTRACT, DraftResult: DRAFT}
        self.calls: list[dict] = []
        self.beta = SimpleNamespace(messages=self)

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        answer = self.answers[kwargs["output_format"]]
        if isinstance(answer, Exception):
            raise answer  # lets a test make Claude fail
        return make_response(answer)


@pytest.fixture(autouse=True)
def fake_claude(monkeypatch):
    """Fixed "today" and a pretend Claude for every page test; put things back afterwards."""
    monkeypatch.setenv("ORDERDESK_TODAY", "2026-12-16")
    fake = SameAnswerClient()
    client.set_client(fake)
    yield fake
    client.set_client(None)
    client.USAGE.clear()


@pytest.fixture(scope="session")
def seeded_file(tmp_path_factory) -> Path:
    """The demo workbook, built once per test run and copied by each test."""
    path = tmp_path_factory.mktemp("seed") / "seeded.xlsx"
    store = LocalStore(path)
    store.ensure_tabs()
    for tab, rows in build_seed(random.Random(42)).items():
        store.replace_all(tab, rows)
    return path


@pytest.fixture(scope="session")
def processed_file(seeded_file, tmp_path_factory) -> Path:
    """The demo workbook after the oldest few live messages have been read, so suggestions are waiting."""
    path = tmp_path_factory.mktemp("processed") / "processed.xlsx"
    shutil.copy(seeded_file, path)
    store = LocalStore(path)
    waiting = sorted((row for row in store.read("Inbox") if row["processed"] == "no"),
                     key=lambda row: (row["received_at"], row["message_id"]))
    client.set_client(SameAnswerClient())  # session fixtures run outside the per-test fake
    for message in waiting[:FEW]:
        process_message(store, message["message_id"])
    client.set_client(None)
    client.USAGE.clear()
    return path


def _copy(source: Path, tmp_path: Path) -> LocalStore:
    target = tmp_path / source.name
    shutil.copy(source, target)
    return LocalStore(target)


@pytest.fixture
def seeded_store(seeded_file, tmp_path) -> LocalStore:
    return _copy(seeded_file, tmp_path)


@pytest.fixture
def processed_store(processed_file, tmp_path) -> LocalStore:
    return _copy(processed_file, tmp_path)


@pytest.fixture
def make_store(seeded_file, tmp_path):
    """Build a small workbook from the given rows, with the demo catalogue."""
    def build(**tabs: list[dict]) -> LocalStore:
        store = LocalStore(tmp_path / "small.xlsx")
        store.ensure_tabs()
        store.replace_all("Catalogue", LocalStore(seeded_file).read("Catalogue"))
        for tab, rows in tabs.items():
            store.replace_all(tab, rows)
        return store
    return build


@pytest.fixture
def empty_store(tmp_path) -> LocalStore:
    """Every tab present, but only the header rows."""
    store = LocalStore(tmp_path / "empty.xlsx")
    store.ensure_tabs()
    return store


@pytest.fixture
def open_page():
    """Returns a function giving an AppTest of the app with this store, optionally on another page.

    The app always starts from Today.py (as `streamlit run app/Today.py` does),
    so page links resolve the same way they do for real.
    """
    def build(store, page: str | None = None, timeout: float = 60) -> AppTest:
        app = AppTest.from_file(str(APP_DIR / "Today.py"), default_timeout=timeout)
        app.session_state["store"] = store
        if page:
            app.switch_page(page)
        return app
    return build
