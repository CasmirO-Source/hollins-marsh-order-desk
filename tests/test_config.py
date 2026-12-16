from datetime import date

from orderdesk.config import load_settings, today


def test_today_override(monkeypatch):
    monkeypatch.setenv("ORDERDESK_TODAY", "2026-12-16")
    assert today() == date(2026, 12, 16)


def test_load_settings_defaults(monkeypatch):
    monkeypatch.setenv("STORE", "sheets")
    monkeypatch.setenv("SHEET_ID", "abc")
    s = load_settings()
    assert s.store == "sheets"
    assert s.sheet_id == "abc"
