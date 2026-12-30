"""Strict converters. Anything unclear raises ValueError."""
import re
import unicodedata
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SUPPORTED_CURRENCIES = {"INR"}
DATE_FORMATS = {"iso": None, "dd-mm-yyyy": "%d-%m-%Y", "dd/mm/yyyy": "%d/%m/%Y",
                "mm/dd/yyyy": "%m/%d/%Y"}
_EXCEL_DATETIME = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(\.\d+)?")

def clean_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())

def clean_id(text: str) -> str:
    value = clean_text(text)  # case is kept: gateway IDs can be case sensitive
    if re.fullmatch(r"\d\.\d+[eE]\+\d+", value):
        raise ValueError("ID is in scientific notation (spreadsheet damage)")
    return value

def clean_currency(text: str) -> str:
    value = clean_text(text).upper()
    if value not in SUPPORTED_CURRENCIES:
        raise ValueError(f"unsupported currency: {value or '(blank)'}")
    return value

def parse_when(text: str, fmt: str, kind: str, from_excel: bool = False) -> str:
    """Return YYYY-MM-DD for dates, or a UTC ISO timestamp. Naive times are IST."""
    value = text.strip()
    if from_excel and _EXCEL_DATETIME.fullmatch(value):
        fmt = "iso"  # a real Excel date cell
    pattern = DATE_FORMATS[fmt]
    moment = datetime.fromisoformat(value) if pattern is None else datetime.strptime(value, pattern)
    date_only = pattern is not None or len(value) == 10
    excel_midnight = from_excel and kind == "date" and moment.tzinfo is None \
        and moment.time().isoformat() == "00:00:00"
    if date_only or excel_midnight:
        return moment.date().isoformat()  # never shifted across timezones
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=IST)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def matching_formats(samples) -> list:
    """Formats that parse every non-blank value. More than one means ambiguous."""
    values = [s for s in samples if s.strip()]
    found = []
    for fmt in DATE_FORMATS:
        try:
            for v in values:
                parse_when(v, fmt, "time")
        except ValueError:
            continue
        if values:
            found.append(fmt)
    return found
