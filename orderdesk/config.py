"""Settings: where the data lives and what "today" is.

Everything comes from environment variables (or a git-ignored .env file) so
secrets never sit in the code.
"""
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Settings:
    store: str = "local"  # "local" = Excel file on disk, "sheets" = real Google Sheet
    sheet_id: str = ""
    service_account_file: str = "credentials/service-account.json"
    local_workbook: Path = Path("data/orderdesk.xlsx")


def load_settings() -> Settings:
    """Read settings from the environment, falling back to safe local defaults."""
    load_dotenv()
    return Settings(
        store=os.getenv("STORE", "local").strip().lower(),
        sheet_id=os.getenv("SHEET_ID", "").strip(),
        service_account_file=os.getenv(
            "GOOGLE_SERVICE_ACCOUNT_FILE", "credentials/service-account.json"
        ),
        local_workbook=Path(os.getenv("LOCAL_WORKBOOK", "data/orderdesk.xlsx")),
    )


def today() -> date:
    """Today's date, overridable with ORDERDESK_TODAY.

    Why: the demo and the tests need a fixed date so "overdue" and delivery
    weeks come out the same every time.
    Pages call this before anything else has read .env, so load it here too.
    load_dotenv() never overrides a variable that is already set.
    """
    load_dotenv()
    override = os.getenv("ORDERDESK_TODAY", "").strip()
    if override:
        return date.fromisoformat(override)
    return date.today()
