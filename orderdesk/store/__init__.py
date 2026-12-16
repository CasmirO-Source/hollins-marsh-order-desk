"""Storage layer: one interface, swappable backends."""
from orderdesk.config import Settings, load_settings
from orderdesk.store.base import RowNotFound, StaleWrite, Store
from orderdesk.store.local import LocalStore
from orderdesk.store.sheets import SheetsStore

__all__ = ["Store", "LocalStore", "SheetsStore", "RowNotFound", "StaleWrite", "get_store"]


def get_store(settings: Settings | None = None) -> Store:
    """Build the store named in the settings ("local" or "sheets")."""
    settings = settings or load_settings()
    if settings.store == "local":
        return LocalStore(settings.local_workbook)
    if settings.store == "sheets":
        return SheetsStore.connect(settings)
    raise ValueError(f"unknown store: {settings.store!r}")
