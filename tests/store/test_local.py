"""Run the shared Store contract against the local Excel workbook."""
import pytest
from openpyxl import load_workbook

from orderdesk.config import Settings
from orderdesk.schema import TABS
from orderdesk.store import LocalStore, get_store
from tests.store import contract


@pytest.fixture
def store(tmp_path):
    return LocalStore(tmp_path / "t.xlsx")


@pytest.mark.parametrize("name", [n for n in dir(contract) if n.startswith("check_") and n != "check_hand_typed_cells_coerced"])
def test_contract(store, name):
    getattr(contract, name)(store)


def test_hand_typed_cells_coerced(store, tmp_path):
    path = tmp_path / "t.xlsx"

    def write_raw(tab, row):
        workbook = load_workbook(path)
        sheet = workbook[tab]
        sheet.append([row.get(column) for column in TABS[tab]])
        workbook.save(path)

    contract.check_hand_typed_cells_coerced(store, write_raw)


def test_header_row_matches_schema(store, tmp_path):
    store.ensure_tabs()
    sheet = load_workbook(tmp_path / "t.xlsx")["Orders"]
    assert [c.value for c in sheet[1]] == TABS["Orders"]


def test_get_store_local(tmp_path):
    store = get_store(Settings(store="local", local_workbook=tmp_path / "x.xlsx"))
    assert isinstance(store, LocalStore)


def test_get_store_unknown_raises(tmp_path):
    with pytest.raises(ValueError):
        get_store(Settings(store="carrier-pigeon"))


@pytest.mark.parametrize("body", ['=HYPERLINK("http://x")', '=IMPORTXML("http://x", "//a")', "=1+1"])
def test_text_starting_with_equals_is_saved_as_text_not_a_formula(store, tmp_path, body):
    """openpyxl saves a str starting with "=" as a formula unless the cell is marked as text.
    A customer message must stay words, in Excel as in the Google Sheet."""
    store.ensure_tabs()
    store.append("Inbox", [{"message_id": "M-00001", "body": body}])
    store.update("Inbox", {"message_id": "M-00001"}, {"subject": body})
    store.update("Inbox", {"message_id": "M-00001"}, {"processed": "yes"})  # the saved file is opened and saved again

    sheet = load_workbook(tmp_path / "t.xlsx")["Inbox"]
    for column in ("body", "subject"):
        cell = sheet.cell(row=2, column=TABS["Inbox"].index(column) + 1)
        assert (cell.value, cell.data_type) == (body, "s")
    assert store.read("Inbox")[0]["body"] == body
