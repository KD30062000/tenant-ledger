import re
from decimal import Decimal

from ledger.constants.transactions import CENTS_PER_DOLLAR


def convert_amount_to_cents(amount):
    if not isinstance(amount, str) or not re.fullmatch(r"[0-9]{1,10}(\.[0-9]{1,2})?", amount):
        raise ValueError("Expected USD decimal string with up to two decimal places")
    cents = int(Decimal(amount) * CENTS_PER_DOLLAR)
    if cents <= 0:
        raise ValueError("Amount must be positive")
    return cents


def format_balance_in_dollars(cents):
    return format(Decimal(cents) / CENTS_PER_DOLLAR, ".2f")
