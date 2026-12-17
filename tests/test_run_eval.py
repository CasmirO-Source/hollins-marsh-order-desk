"""The whole script end to end, with a FakeClient: no network, no cost."""

import json

from evals import run_eval
import pytest

from orderdesk.ai import client
from orderdesk.ai.client import AIError
from orderdesk.evaluation import summarise
from orderdesk.ai.schemas import ExtractResult, FieldFinding, MatchResult
from tests.ai.fake_client import FakeClient, make_response


@pytest.fixture(autouse=True)
def reset_client():
    """Each test installs its own FakeClient; put things back afterwards."""
    yield
    client.set_client(None)
    client.USAGE.clear()


def make_case(case_id, sender, expected):
    return {
        "case_id": case_id, "about": f"tiny case {case_id}",
        "message": {"message_id": f"M-{case_id}", "channel": "email", "received_at": "2026-12-10 09:00", "sender": sender, "sender_name": "A Person",
                    "subject": "", "body": "Pigeon Grey please"},
        "before": {"customers": [{"customer_id": "C-1", "name": "A Person", "email": "a@example.com", "phone": "",
                                  "instagram": "", "whatsapp": "", "postcode": ""}],
                   "orders": [{"order_id": "HM-1", "customer_id": "C-1", "status": "Spec in progress", "created": "2026-11-01"}],
                   "items": [{"order_id": "HM-1", "item_no": 1, "product": "Vanity unit"}]},
        "expected": expected,
    }


def test_end_to_end_with_fake_client(tmp_path, capsys):
    cases = [
        # Known sender with one open order: matched by a rule, so only extract calls Claude.
        make_case("T-1", "a@example.com", {"decision": "existing_order", "order_id": "HM-1",
                                           "fields": [{"item_no": 1, "field": "paint_colour", "value": "Pigeon Grey"}]}),
        # Unknown sender: Claude is asked to match; the real answer is "not an order".
        make_case("T-2", "spam@example.com", {"decision": "not_an_order", "order_id": None, "fields": []}),
    ]
    cases_file = tmp_path / "cases.jsonl"
    cases_file.write_text("\n".join(json.dumps(c) for c in cases), encoding="utf-8")

    finding = FieldFinding(item_no=1, new_item_ref=None, field="paint_colour", value="Lamp Black",
                           quote="Pigeon Grey please", confidence="low", change_of_mind=False)
    extract = ExtractResult(summary="", findings=[finding], new_items=[], customer_questions=[],
                            urgent=False, urgent_reason=None, contact=None)
    match = MatchResult(decision="not_an_order", order_id=None, customer_id=None, confidence="high", reason="spam")
    client.set_client(FakeClient(make_response(extract), make_response(match)))

    out = tmp_path / "results"
    code = run_eval.main(["--yes", "--cases", str(cases_file), "--out", str(out)])

    assert code == 0
    files = list(out.glob("*.md"))
    assert len(files) == 1
    text = files[0].read_text()
    assert "Match accuracy | 2 of 2 (100%)" in text
    assert "Field recall (expected fields found) | 0 of 1 (0%)" in text
    assert "## Misses" in text and "T-1" in text and "Pigeon Grey please" in text
    assert "Results written to" in capsys.readouterr().out


def test_no_credentials_exits_one(tmp_path, capsys):
    case = make_case("T-3", "spam@example.com", {"decision": "not_an_order", "order_id": None, "fields": []})
    cases_file = tmp_path / "cases.jsonl"
    cases_file.write_text(json.dumps(case), encoding="utf-8")
    client.set_client(FakeClient(AIError("Claude credentials missing: run 'ant auth login'")))

    code = run_eval.main(["--yes", "--cases", str(cases_file), "--out", str(tmp_path / "r")])

    assert code == 1
    assert "credentials missing" in capsys.readouterr().out
    assert not (tmp_path / "r").exists()


def test_answering_no_cancels(tmp_path, monkeypatch, capsys):
    cases_file = tmp_path / "cases.jsonl"
    cases_file.write_text(json.dumps(make_case("T-4", "x@example.com", {"decision": "not_an_order", "order_id": None, "fields": []})))
    monkeypatch.setattr("builtins.input", lambda _: "n")
    assert run_eval.main(["--cases", str(cases_file), "--out", str(tmp_path / "r")]) == 0
    assert "rough cost" in capsys.readouterr().out


def test_report_says_na_when_nothing_to_measure():
    text = run_eval.format_report(summarise([], 0.0))
    assert "| Match accuracy | n/a |" in text
    assert "n/a (no wrong findings)" in text
    assert "100%" not in text


def test_mid_run_error_saves_partial_results(tmp_path):
    cases = [make_case("T-1", "x@example.com", {"decision": "not_an_order", "order_id": None, "fields": []}),
             make_case("T-2", "y@example.com", {"decision": "not_an_order", "order_id": None, "fields": []})]
    cases_file = tmp_path / "cases.jsonl"
    cases_file.write_text("\n".join(json.dumps(c) for c in cases))
    match = MatchResult(decision="not_an_order", order_id=None, customer_id=None, confidence="high", reason="")
    client.set_client(FakeClient(make_response(match), AIError("Claude is busy")))

    code = run_eval.main(["--yes", "--cases", str(cases_file), "--out", str(tmp_path / "r")])

    assert code == 1
    text = next((tmp_path / "r").glob("*.md")).read_text()
    assert "Stopped after 1 of 2 cases: Claude is busy" in text


def test_case_with_missing_order_is_a_scored_miss(tmp_path):
    case = make_case("T-5", "a@example.com", {"decision": "existing_order", "order_id": "HM-404", "fields": []})
    cases_file = tmp_path / "cases.jsonl"
    cases_file.write_text(json.dumps(case))
    code = run_eval.main(["--yes", "--cases", str(cases_file), "--out", str(tmp_path / "r")])
    assert code == 0
    assert "not in its 'before' data" in next((tmp_path / "r").glob("*.md")).read_text()
