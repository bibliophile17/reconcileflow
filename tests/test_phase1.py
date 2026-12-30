import csv
import pytest
from openpyxl import Workbook
from scripts.generate_sample_data import generate
from src.ingestion.loaders import load_table
from src.money import format_paise, parse_paise

@pytest.fixture(scope="module")
def data(tmp_path_factory):
    out = tmp_path_factory.mktemp("data")
    generate(out)
    return out

def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def test_same_seed_same_files(data, tmp_path):
    generate(tmp_path)
    for f in data.rglob("*.*"):
        assert f.read_bytes() == (tmp_path / f.relative_to(data)).read_bytes()

def test_lines_add_up_to_batch_net(data):
    lines = read(data / "sources/settlement_lines.csv")
    for batch in read(data / "sources/settlements.csv"):
        total = sum(parse_paise(x["net"]) for x in lines if x["settlement_id"] == batch["settlement_id"])
        assert total == parse_paise(batch["net_amount"]) > 0

def test_bank_differs_only_where_planted(data):
    truth = {r["entity_id"]: r["scenario"] for r in read(data / "ground_truth/scenarios.csv")}
    bank = {r["narration"]: parse_paise(r["credit"]) for r in read(data / "sources/bank.csv")}
    for b in read(data / "sources/settlements.csv"):
        credit = bank.get(f"NEFT {b['utr']} GATEWAY")
        case = truth[b["settlement_id"]]
        if case == "missing_bank_deposit":
            assert credit is None
        else:
            gap = parse_paise(b["net_amount"]) - credit
            assert gap == (5000 if case == "bank_shortfall" else 0)

def test_money():
    assert parse_paise("1,00,000.50") == 10000050
    assert format_paise(-5) == "-0.05"
    for bad in ["", "abc", "1.005", "NaN", "1e3", "1,2,3"]:
        with pytest.raises(ValueError):
            parse_paise(bad)

def test_loader_accounts_for_every_row(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("id,amt\n007,10\n\nbad\n", encoding="utf-8")
    t = load_table(f)
    assert t.rows == ((2, {"id": "007", "amt": "10"}),)
    assert [r[0] for r in t.rejected] == [3, 4]

def test_loader_xlsx(tmp_path):
    book = Workbook()
    book.active.append(["id", "amt"])
    book.active.append(["007", "10.00"])
    book.save(tmp_path / "a.xlsx")
    assert load_table(tmp_path / "a.xlsx").rows[0][1] == {"id": "007", "amt": "10.00"}
