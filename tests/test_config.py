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


def test_today_reads_env_file_on_first_call(monkeypatch):
    """Streamlit's first render calls today() before anything else has loaded
    .env, so today() must load it itself."""
    import orderdesk.config as config

    monkeypatch.delenv("ORDERDESK_TODAY", raising=False)

    def fake_load_dotenv(*args, **kwargs):
        # Stands in for reading a .env file that sets the demo date.
        monkeypatch.setenv("ORDERDESK_TODAY", "2026-12-16")
        return True

    monkeypatch.setattr(config, "load_dotenv", fake_load_dotenv)
    assert today() == date(2026, 12, 16)
