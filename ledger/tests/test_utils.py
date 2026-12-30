from datetime import date

from django.test import SimpleTestCase

from ledger.utils.dates import get_month_date_range
from ledger.utils.money import format_balance_in_dollars, convert_amount_to_cents


class LedgerUtilityTests(SimpleTestCase):
    def test_december_ends_at_next_year(self):
        self.assertEqual(get_month_date_range("2024-12"), (date(2024, 12, 1), date(2025, 1, 1)))

    def test_exact_cents(self):
        self.assertEqual(convert_amount_to_cents("0.29"), 29)
        self.assertEqual(format_balance_in_dollars(-29), "-0.29")
        self.assertEqual(format_balance_in_dollars(0), "0.00")
