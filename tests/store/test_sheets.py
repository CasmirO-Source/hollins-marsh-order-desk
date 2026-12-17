"""Run the shared Store contract against SheetsStore, using a fake spreadsheet.

No test here touches Google: the fake only imitates the few gspread calls we use.
"""
import gspread
import pytest

from orderdesk.config import Settings
from orderdesk.schema import TABS
from orderdesk.store import SheetsStore, StaleWrite, get_store
from orderdesk.store import sheets
from orderdesk.store.sheets import column_letters
from tests.store import contract
from tests.store.fake_gspread import FakeSpreadsheet

HAND_TYPED = "check_hand_typed_cells_coerced"


@pytest.fixture
def spreadsheet():
    return FakeSpreadsheet()


@pytest.fixture
def store(spreadsheet):
    return SheetsStore(spreadsheet)


@pytest.mark.parametrize("name", [n for n in dir(contract) if n.startswith("check_") and n != HAND_TYPED])
def test_contract(store, name):
    getattr(contract, name)(store)


def test_hand_typed_cells_coerced(store, spreadsheet):
    def write_raw(tab, row):
        spreadsheet.sheet(tab).values.append([str(row.get(column) or "") for column in TABS[tab]])

    contract.check_hand_typed_cells_coerced(store, write_raw)


def test_header_row_matches_schema(store, spreadsheet):
    store.ensure_tabs()
    assert spreadsheet.sheet("Orders").values[0] == TABS["Orders"]


def test_ensure_tabs_fills_in_an_empty_existing_tab(store, spreadsheet):
    spreadsheet.add_worksheet("Orders", 100, 12)  # a blank tab someone created by hand
    store.ensure_tabs()
    assert spreadsheet.sheet("Orders").values[0] == TABS["Orders"]


def test_cache_is_used_within_30s(store, spreadsheet):
    store.ensure_tabs()
    store.read("Orders")
    store.read("Orders")
    assert spreadsheet.sheet("Orders").reads == 1


def test_cache_expires_after_30s(store, spreadsheet, monkeypatch):
    store.ensure_tabs()
    now = [1000.0]
    monkeypatch.setattr(sheets.time, "monotonic", lambda: now[0])
    store.read("Orders")
    now[0] += 31
    store.read("Orders")
    assert spreadsheet.sheet("Orders").reads == 2


def test_write_and_refresh_clear_the_cache(store, spreadsheet):
    store.ensure_tabs()
    store.read("Orders")
    store.append("Orders", [{"order_id": "HM-1001"}])
    assert [r["order_id"] for r in store.read("Orders")] == ["HM-1001"]  # not the stale empty list
    spreadsheet.sheet("Orders").values.append(["HM-1002"])  # hand edit
    assert len(store.read("Orders")) == 1  # still cached
    store.refresh()
    assert len(store.read("Orders")) == 2


def test_update_reads_fresh_values(store, spreadsheet):
    store.ensure_tabs()
    store.append("Orders", [{"order_id": "HM-1001", "status": "Enquiry"}])
    assert store.read("Orders")[0]["status"] == "Enquiry"  # fills the cache
    # Someone edits the Sheet behind the store's back, inside the 30 seconds.
    status_column = TABS["Orders"].index("status")
    spreadsheet.sheet("Orders").values[1][status_column] = "Quoted"
    with pytest.raises(StaleWrite) as caught:
        store.update("Orders", {"order_id": "HM-1001"}, {"status": "Paid"}, expect={"status": "Enquiry"})
    assert caught.value.actual == "Quoted"
    assert spreadsheet.sheet("Orders").values[1][status_column] == "Quoted"


def test_update_writes_only_the_changed_cells(store, spreadsheet):
    store.ensure_tabs()
    store.append("Orders", [{"order_id": "HM-1001", "status": "Enquiry", "delivery_postcode": "SW1A 1AA"}])
    postcode = TABS["Orders"].index("delivery_postcode")
    spreadsheet.sheet("Orders").values[1][postcode + 1 :] = ["=1+1"] * (len(TABS["Orders"]) - postcode - 1)
    store.update("Orders", {"order_id": "HM-1001"}, {"status": "Quoted"})
    line = spreadsheet.sheet("Orders").values[1]
    assert line[TABS["Orders"].index("status")] == "Quoted"
    assert line[postcode + 1 :] == ["=1+1"] * (len(TABS["Orders"]) - postcode - 1)  # untouched


def test_update_works_past_column_z(store, spreadsheet):
    store.ensure_tabs()
    store.append("Suggestions", [{"suggestion_id": "S-00001"}])
    last = TABS["Suggestions"][-1]
    store.update("Suggestions", {"suggestion_id": "S-00001"}, {last: "x"})
    assert store.read("Suggestions")[0][last] == "x"


def test_get_store_sheets_calls_connect(monkeypatch):
    sentinel = object()
    monkeypatch.setattr(SheetsStore, "connect", classmethod(lambda cls, settings: sentinel))
    assert get_store(Settings(store="sheets")) is sentinel


@pytest.mark.parametrize("body", ['=HYPERLINK("http://x")', '=IMPORTXML("http://x", "//a")'])
def test_all_writes_use_raw_so_equals_text_is_never_a_formula(store, spreadsheet, body):
    store.ensure_tabs()
    store.append("Inbox", [{"message_id": "M-00001", "body": body}])
    store.update("Inbox", {"message_id": "M-00001"}, {"subject": "+1 hi"})
    store.replace_all("Inbox", [{"message_id": "M-00002", "body": body}])
    row = store.read("Inbox")[0]
    assert row["body"] == body
    modes = spreadsheet.sheet("Inbox").write_modes
    assert len(modes) >= 3 and set(modes) == {"RAW"}
    assert {m for sheet in spreadsheet.worksheets() for m in sheet.write_modes} == {"RAW"}


def _reverse_header(spreadsheet, tab):
    """Act like a person who dragged the columns into a different order."""
    sheet = spreadsheet.sheet(tab)
    sheet.values = [list(reversed(line)) for line in sheet.values]


def test_columns_found_by_live_header_after_reordering(store, spreadsheet):
    store.ensure_tabs()
    store.append("Orders", [{"order_id": "HM-1001", "status": "Enquiry"}])
    _reverse_header(spreadsheet, "Orders")
    store.append("Orders", [{"order_id": "HM-1002", "status": "Quoted", "delivery_postcode": "SW1A 1AA"}])
    store.update("Orders", {"order_id": "HM-1001"}, {"status": "Paid", "customer_id": "C-0001"}, expect={"status": "Enquiry"})
    rows = {r["order_id"]: r for r in store.read("Orders")}
    assert rows["HM-1001"]["status"] == "Paid" and rows["HM-1001"]["customer_id"] == "C-0001"
    assert rows["HM-1002"]["status"] == "Quoted" and rows["HM-1002"]["delivery_postcode"] == "SW1A 1AA"
    line = dict(zip(spreadsheet.sheet("Orders").values[0], spreadsheet.sheet("Orders").values[1]))
    assert line["status"] == "Paid"


def test_missing_header_column_gives_clear_error(store, spreadsheet):
    store.ensure_tabs()
    sheet = spreadsheet.sheet("Orders")
    gone = sheet.values[0].index("status")
    sheet.values[0][gone] = "state"
    for action in (
        lambda: store.append("Orders", [{"order_id": "HM-1001"}]),
        lambda: store.update("Orders", {"order_id": "HM-1001"}, {"fitting": "yes"}),
    ):
        with pytest.raises(ValueError) as caught:
            action()
        assert "Orders" in str(caught.value) and "status" in str(caught.value) and "ensure_tabs" in str(caught.value)


def test_non_adjacent_changes_never_touch_cells_in_between(store, spreadsheet):
    store.ensure_tabs()
    store.append("Orders", [{"order_id": "HM-1001", "status": "Enquiry", "notes": "old"}])
    columns = TABS["Orders"]
    status, notes = columns.index("status"), columns.index("notes")
    between = next(i for i in range(status + 1, notes))
    sheet = spreadsheet.sheet("Orders")
    store.read("Orders")  # the store has now seen the row
    sheet.values[1][between] = "typed by hand after the read"
    sheet.update_ranges.clear()
    store.update("Orders", {"order_id": "HM-1001"}, {"status": "Quoted", "notes": "new"})
    assert sheet.values[1][between] == "typed by hand after the read"
    assert sorted(sheet.update_ranges) == sorted([f"{column_letters(status + 1)}2", f"{column_letters(notes + 1)}2"])
    assert sheet.values[1][status] == "Quoted" and sheet.values[1][notes] == "new"


def test_connect_retries_when_google_says_slow_down(monkeypatch):
    """Google answers 429 (too many requests) when we read too often. gspread's
    BackOffHTTPClient waits and tries again instead of crashing the page."""
    seen = {}

    class FakeClient:
        def open_by_key(self, key):
            seen["key"] = key
            return FakeSpreadsheet()

    def fake_service_account(**kwargs):
        seen.update(kwargs)
        return FakeClient()

    monkeypatch.setattr(sheets.gspread, "service_account", fake_service_account)
    store = SheetsStore.connect(Settings(store="sheets", sheet_id="abc", service_account_file="sa.json"))
    assert isinstance(store, SheetsStore)
    assert seen == {"filename": "sa.json", "http_client": sheets.gspread.BackOffHTTPClient, "key": "abc"}


def test_header_names_typed_with_spaces_still_match(store, spreadsheet):
    store.ensure_tabs()
    store.append("Orders", [{"order_id": "HM-1001", "status": "Enquiry"}])
    header = spreadsheet.sheet("Orders").values[0]
    header[header.index("status")] = " status "  # a stray space typed into the header cell
    store.refresh()
    assert store.read("Orders")[0]["status"] == "Enquiry"


def test_next_id_reads_the_sheet_fresh_not_from_the_cache(store, spreadsheet):
    """Two people may add rows within 30 seconds: a cached read would hand out an ID that is already taken."""
    store.ensure_tabs()
    store.append("Orders", [{"order_id": "HM-1001"}])
    store.read("Orders")  # now cached
    spreadsheet.sheet("Orders").values.append(["HM-1002"])  # a colleague's row, added a moment ago
    assert store.next_id("Orders", "order_id", "HM-", 4) == "HM-1003"


@pytest.mark.parametrize("problem", [PermissionError(), gspread.SpreadsheetNotFound()])
def test_a_sheet_we_cannot_open_says_how_to_fix_it(monkeypatch, problem):
    """gspread's own errors here are blank or cryptic; the page shows ours instead."""
    class FakeClient:
        def open_by_key(self, key):
            raise problem

    monkeypatch.setattr(sheets.gspread, "service_account", lambda **kwargs: FakeClient())
    with pytest.raises(type(problem)) as caught:
        SheetsStore.connect(Settings(store="sheets", sheet_id="abc", service_account_file="credentials/sa.json"))
    assert str(caught.value) == ("Share the Sheet with the client_email in credentials/sa.json as Editor, "
                                 "and check the Sheets and Drive APIs are on.")
