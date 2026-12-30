"""Apply a reviewed mapping. Every source row ends up accepted or rejected."""
from dataclasses import dataclass
from src.money import parse_paise
from src.schemas.fields import SCHEMAS
from src.normalization.values import clean_currency, clean_id, clean_text, parse_when

@dataclass(frozen=True)
class Record:
    source_type: str
    file_name: str
    sha256: str
    row_number: int
    raw: dict
    values: dict
    warnings: tuple

@dataclass(frozen=True)
class Rejected:
    file_name: str
    row_number: int
    reasons: tuple
    raw: object

def check_mapping(source_type, mapping, columns) -> list:
    errors = []
    for field, (_, required, _) in SCHEMAS[source_type].items():
        if required and not mapping.get(field):
            errors.append(f"missing required column: {field}")
    used = [c for c in mapping.values() if c]
    errors += [f"column not in file: {c}" for c in used if c not in columns]
    errors += [f"column mapped twice: {c}" for c in sorted(set(used)) if used.count(c) > 1]
    return errors

def _convert(kind, text, date_format, from_excel):
    if kind in ("positive", "signed"):
        paise = parse_paise(text)
        if kind == "positive" and paise <= 0:
            raise ValueError("amount must be greater than zero")
        return paise
    if kind in ("time", "date"):
        return parse_when(text, date_format, kind, from_excel)
    return {"id": clean_id, "text": clean_text, "currency": clean_currency}[kind](text)

def normalize(table, source_type, mapping, date_format="iso"):
    errors = check_mapping(source_type, mapping, table.columns)
    if errors:
        raise ValueError("; ".join(errors))
    from_excel = table.file_name.lower().endswith(".xlsx")
    accepted, seen = [], {}
    rejected = [Rejected(table.file_name, n, (why,), raw) for n, why, raw in table.rejected]
    for number, raw in table.rows:
        values, reasons, warnings = {}, [], []
        for field, (kind, _, blank_ok) in SCHEMAS[source_type].items():
            column = mapping.get(field)
            if not column:
                if kind == "currency":
                    values[field] = "INR"
                    warnings.append("currency assumed INR (no column)")
                continue
            text = raw[column]
            if not text.strip():
                if blank_ok:
                    values[field] = None
                else:
                    reasons.append(f"{field}: blank")
                continue
            try:
                key = field + "_paise" if kind in ("positive", "signed") else field
                values[key] = _convert(kind, text, date_format, from_excel)
            except ValueError as error:
                reasons.append(f"{field}: {error}")
        signature = tuple(raw[c] for c in table.columns)
        first = seen.setdefault(signature, number)
        if first != number:
            warnings.append(f"duplicate of row {first}")  # kept: it is evidence
        if reasons:
            rejected.append(Rejected(table.file_name, number, tuple(reasons + warnings), raw))
        else:
            accepted.append(Record(source_type, table.file_name, table.sha256, number,
                                   dict(raw), values, tuple(warnings)))
    return accepted, sorted(rejected, key=lambda r: r.row_number)
