"""The product catalogue: what the company actually makes and sells.

Why: AI may only suggest things that exist here. This is the list that every
suggestion is checked against, and the source of every price.
"""

from dataclasses import dataclass
from decimal import Decimal


def _normalise(text: object) -> str:
    """Lower-case and collapse spaces so "Hague  green" matches "Hague Green"."""
    return " ".join(str(text or "").lower().split())


@dataclass(frozen=True)
class CatalogueEntry:
    category: str
    name: str
    code: str
    price_ex_vat: Decimal
    weight_kg: float
    width_band_max_mm: "int | None"
    notes: str

    @classmethod
    def from_row(cls, row: dict) -> "CatalogueEntry":
        """Build an entry from a Catalogue-tab row (prices go through str so 0.1 stays 0.1)."""
        band = row.get("width_band_max_mm")
        return cls(
            category=str(row["category"]).strip(),
            name=str(row["name"]).strip(),
            code=str(row["code"]).strip(),
            price_ex_vat=Decimal(str(row.get("price_ex_vat") or 0)),
            weight_kg=float(row.get("weight_kg") or 0),
            width_band_max_mm=int(band) if band not in (None, "") else None,
            notes=str(row.get("notes") or ""),
        )


class Catalogue:
    """All catalogue entries, with lookups that ignore case and stray spaces."""

    def __init__(self, entries: "list[CatalogueEntry]") -> None:
        self.entries = entries

    @classmethod
    def from_rows(cls, rows: "list[dict]") -> "Catalogue":
        return cls([CatalogueEntry.from_row(row) for row in rows])

    def options(self, category: str) -> "list[str]":
        """Unique names in a category, in catalogue order (products repeat once per band)."""
        names: list[str] = []
        for entry in self.entries:
            if entry.category == category and entry.name not in names:
                names.append(entry.name)
        return names

    def find(self, category: str, value: str) -> "CatalogueEntry | None":
        """Match by name or code. A product name returns its first (smallest) band row."""
        wanted = _normalise(value)
        if not wanted:
            return None
        for entry in self.entries:
            if entry.category == category and wanted in (_normalise(entry.name), _normalise(entry.code)):
                return entry
        return None

    def product_band(self, product: str, width_mm: int) -> "CatalogueEntry | None":
        """The smallest width band of this product that fits, or None if it is too wide."""
        wanted = _normalise(product)
        bands = [
            e for e in self.entries
            if e.category == "product" and _normalise(e.name) == wanted and e.width_band_max_mm is not None
        ]
        for entry in sorted(bands, key=lambda e: e.width_band_max_mm):
            if width_mm <= entry.width_band_max_mm:
                return entry
        return None

    def service(self, name: str) -> CatalogueEntry:
        """A service such as Delivery or Fitting. Raises KeyError if it is missing."""
        entry = self.find("service", name)
        if entry is None:
            raise KeyError(f"No service called {name!r} in the catalogue")
        return entry
