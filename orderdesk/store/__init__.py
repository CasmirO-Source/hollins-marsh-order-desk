"""Storage layer: one interface, swappable backends."""
from orderdesk.config import Settings, load_settings
from orderdesk.store.base import RowNotFound, StaleWrite, Store
from orderdesk.store.local import LocalStore

__all__ = ["Store", "LocalStore", "RowNotFound", "StaleWrite", "get_store"]


def get_store(settings: Settings | None = None) -> Store:
    """Build the store named in the settings ("local" now; "sheets" arrives in Task 3)."""
    settings = settings or load_settings()
    if settings.store == "local":
        return LocalStore(settings.local_workbook)
    raise ValueError(f"unknown store: {settings.store!r}")
