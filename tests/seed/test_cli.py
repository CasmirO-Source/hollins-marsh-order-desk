"""`python -m orderdesk.seed`: writes every tab, and refuses to overwrite real data by accident."""
import random

from orderdesk.schema import TABS
from orderdesk.seed.__main__ import main
from orderdesk.seed.generate import build_seed
from orderdesk.store import LocalStore


def test_seed_reset_writes_every_tab(tmp_path, monkeypatch):
    path = tmp_path / "seeded.xlsx"
    monkeypatch.setenv("LOCAL_WORKBOOK", str(path))
    assert main(["--store", "local", "--reset"]) == 0
    expected = build_seed(random.Random(42))
    store = LocalStore(path)
    assert len(store.read("Orders")) == len(expected["Orders"])
    for tab in TABS:
        assert len(store.read(tab)) == len(expected[tab]), tab


def test_seed_without_reset_refuses_when_orders_exist(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("LOCAL_WORKBOOK", str(tmp_path / "seeded.xlsx"))
    assert main(["--store", "local"]) == 0  # empty workbook: seeding is allowed
    capsys.readouterr()
    assert main(["--store", "local"]) == 1
    assert "Sheet already has data; use --reset" in capsys.readouterr().err
