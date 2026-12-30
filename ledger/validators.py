import re

from .constants.transactions import CURRENCY, IMPORT_DIRECTION, IMPORT_FIELDS
from .utils.dates import parse_date
from .utils.money import parse_cents


def validate_row(row):
    if not isinstance(row, dict) or set(row) != IMPORT_FIELDS:
        raise ValueError("Missing or unexpected fields")
    for field in ("external_id", "client_ref"):
        if not isinstance(row[field], str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", row[field]):
            raise ValueError(f"Invalid {field}")
    kind = row["type"]
    if not isinstance(kind, str) or kind not in IMPORT_DIRECTION:
        raise ValueError("Invalid type")
    if row["currency"] != CURRENCY:
        raise ValueError("Only USD supported")
    return {
        "client_ref": row["client_ref"],
        "kind": kind,
        "cents": parse_cents(row["amount"]) * IMPORT_DIRECTION[kind],
        "effective": parse_date(row["date"]),
    }
