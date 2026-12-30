import csv
import pytest
from openpyxl import Workbook
from scripts.generate_sample_data import generate
from src.ingestion.loaders import load_table
from src.normalization.normalize import check_mapping, normalize
from src.normalization.values import clean_id, matching_formats, parse_when
from src.schemas.fields import suggest_mapping

SOURCES = {"orders": ("orders", "iso"), "payments": ("gateway", "iso"),
           "refunds": ("refunds", "dd-mm-yyyy"), "settlement_lines": ("settlement_lines", "iso"),
           "settlements": ("settlements", "iso"), "bank": ("bank", "dd/mm/yyyy")}

def test_generated_sources_map_and_normalise(tmp_path):
    generate(tmp_path)
    rejected_counts, duplicates = {}, {}
    for source_type, (name, fmt) in SOURCES.items():
        table = load_table(tmp_path / "sources" / f"{name}.csv")
        mapping = suggest_mapping(source_type, table.columns)
        assert check_mapping(source_type, mapping, table.columns) == []
        good, bad = normalize(table, source_type, mapping, fmt)
        assert len(good) + len(bad) == len(table.rows) + len(table.rejected)
        rejected_counts[source_type] = len(bad)
        duplicates[source_type] = sum("duplicate of" in " ".join(r.warnings) for r in good)
    assert rejected_counts == {**dict.fromkeys(SOURCES, 0), "orders": 10}
    assert duplicates == {**dict.fromkeys(SOURCES, 0), "payments": 20, "refunds": 10}

def make(tmp_path, text):
    path = tmp_path / "o.csv"
    path.write_text(text, encoding="utf-8")
    return load_table(path)

MAPPING = {"order_id": "id", "amount": "amt", "occurred_at": "at", "currency": "ccy"}

def test_invalid_rows_give_every_reason_and_keep_source(tmp_path):
    table = make(tmp_path, "id,amt,at,ccy\nA1,10.50,2026-09-01,inr\n,abc,31/31/2026,USD\nA2,-1,2026-09-01,INR\n")
    good, bad = normalize(table, "orders", MAPPING)
    assert good[0].values["amount_paise"] == 1050
    assert (good[0].file_name, good[0].row_number, good[0].raw["ccy"]) == ("o.csv", 2, "inr")
    assert [r.row_number for r in bad] == [3, 4]
    assert len(bad[0].reasons) == 4
    assert bad[0].raw["amt"] == "abc"

def test_mapping_problems_block_import(tmp_path):
    table = make(tmp_path, "id,amt\nA1,1\n")
    with pytest.raises(ValueError, match="missing required column"):
        normalize(table, "orders", {"order_id": "id", "amount": "amt"})
    assert any("twice" in e for e in check_mapping("orders", {**MAPPING, "amount": "id"}, ("id",)))
    assert "amount" not in suggest_mapping("orders", ("amount", "amt"))

def test_dates():
    assert parse_when("2026-09-02T00:10:00+05:30", "iso", "time") == "2026-09-01T18:40:00Z"
    assert parse_when("2026-09-02 00:10:00", "iso", "time") == "2026-09-01T18:40:00Z"
    assert parse_when("02/09/2026", "dd/mm/yyyy", "date") == "2026-09-02"
    assert matching_formats(["03/04/2026"]) == ["dd/mm/yyyy", "mm/dd/yyyy"]
    assert matching_formats(["13/04/2026"]) == ["dd/mm/yyyy"]

def test_ids_keep_case_and_reject_spreadsheet_damage():
    assert clean_id("  pay_AbC ") == "pay_AbC"
    with pytest.raises(ValueError):
        clean_id("1.23457E+15")

def test_xlsx_date_cell(tmp_path):
    from datetime import datetime
    book = Workbook()
    book.active.append(["at", "narration", "credit"])
    book.active.append([datetime(2026, 9, 15), "NEFT X", 100.1])
    book.save(tmp_path / "b.xlsx")
    table = load_table(tmp_path / "b.xlsx")
    good, bad = normalize(table, "bank", {"occurred_at": "at", "narration": "narration", "amount": "credit"}, "dd/mm/yyyy")
    assert not bad
    assert (good[0].values["occurred_at"], good[0].values["amount_paise"]) == ("2026-09-15", 10010)
