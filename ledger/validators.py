import re

from .constants.transactions import CURRENCY, IMPORT_FIELDS, IMPORT_TYPES, OUTFLOW_TYPES
from .utils.dates import parse_date
from .utils.money import convert_amount_to_cents


def validate_transaction(row):
    """Validate one import row and return the fields used to compare retries."""
    if not isinstance(row, dict) or set(row) != IMPORT_FIELDS:
        raise ValueError("Missing or unexpected fields")

    # Colons are reserved for system-generated IDs such as reverse:123.
    for field in ("external_id", "client_ref"):
        identifier = row[field]
        if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", identifier):
            raise ValueError(f"Invalid {field}")

    transaction_type = row["type"]
    if not isinstance(transaction_type, str) or transaction_type not in IMPORT_TYPES:
        raise ValueError("Invalid type")
    if row["currency"] != CURRENCY:
        raise ValueError("Only USD supported")

    amount_cents = convert_amount_to_cents(row["amount"])
    if transaction_type in OUTFLOW_TYPES:
        amount_cents = -amount_cents

    return {
        "client_ref": row["client_ref"],
        "kind": transaction_type,
        "cents": amount_cents,
        "effective": parse_date(row["date"]),
    }
