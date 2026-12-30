from datetime import date

from django.test import SimpleTestCase

from ledger.utils.dates import month_bounds
from ledger.utils.money import format_balance, parse_cents


class LedgerUtilityTests(SimpleTestCase):
    def test_december_ends_at_next_year(self):
        self.assertEqual(month_bounds("2024-12"), (date(2024, 12, 1), date(2025, 1, 1)))

    def test_exact_cents(self):
        self.assertEqual(parse_cents("0.29"), 29)
        self.assertEqual(format_balance(-29), "-0.29")
        self.assertEqual(format_balance(0), "0.00")
