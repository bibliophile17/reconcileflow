"""Money is stored as integer paise. No floats."""
import re
from decimal import Decimal

_AMOUNT = re.compile(r"-?(\d+|\d{1,3}(,\d{2,3})+)(\.\d{1,2})?")

def parse_paise(text: str) -> int:
    value = text.strip()
    if not _AMOUNT.fullmatch(value):
        raise ValueError(f"invalid amount: {text!r}")
    return int(Decimal(value.replace(",", "")) * 100)

def format_paise(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    rupees, p = divmod(abs(paise), 100)
    return f"{sign}{rupees}.{p:02d}"
