"""Read CSV/XLSX as text, keeping row numbers. Nothing is dropped silently."""
import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path
from openpyxl import load_workbook

@dataclass(frozen=True)
class RawTable:
    file_name: str
    sha256: str
    columns: tuple
    rows: tuple      # (row_number, {column: text})
    rejected: tuple  # (row_number, reason, values)

def _read(path: Path) -> list:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.reader(f, strict=True))
    if path.suffix.lower() == ".xlsx":
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            return [["" if c is None else str(c) for c in r]
                    for r in book.worksheets[0].iter_rows(values_only=True)]
        finally:
            book.close()
    raise ValueError(f"unsupported file type: {path.suffix}")

def load_table(path) -> RawTable:
    path = Path(path)
    data = _read(path)
    if not data:
        raise ValueError("file is empty")
    header = tuple(h.strip() for h in data[0])
    if len(set(header)) != len(header) or "" in header:
        raise ValueError("header has blank or repeated column names")
    rows, rejected = [], []
    for number, values in enumerate(data[1:], start=2):  # header is row 1
        if not any(v.strip() for v in values):
            rejected.append((number, "blank row", tuple(values)))
        elif len(values) != len(header):
            rejected.append((number, "wrong number of columns", tuple(values)))
        else:
            rows.append((number, dict(zip(header, values))))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return RawTable(path.name, digest, header, tuple(rows), tuple(rejected))
