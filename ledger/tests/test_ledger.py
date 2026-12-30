import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.db import connections
from django.test import Client, TestCase, TransactionTestCase

from ledger.factories import EntryFactory
from ledger.models import Entry

DEPOSIT = {
    "external_id": "T1",
    "client_ref": "C1",
    "type": "deposit",
    "currency": "USD",
    "amount": "10.10",
    "date": "2024-01-01",
}
BALANCE = "/clients/C1/balance"
HISTORY = "/clients/C1/history"


KEYS = json.dumps({
    "a": ["A", "alice", "advisor"], "b": ["B", "bob", "advisor"],
    "s": ["A", "sam", "support"],
})


def api(key="a"):
    return Client(HTTP_X_API_KEY=key)


def post(rows, key="a"):
    return api(key).post("/transactions/bulk", rows, content_type="application/json")


def statuses(rows, key="a"):
    results = post(rows, key).json()["results"]
    return [result["status"] for result in results]


@patch.dict("os.environ", LEDGER_KEYS=KEYS)
class LedgerTests(TestCase):
    def test_invalid_row_does_not_block_valid_deposit(self):
        invalid_values = [
            {}, None, {"amount": "-1"}, {"amount": "0"}, {"amount": "0.001"},
            {"amount": 1.2}, {"currency": "XYZ"}, {"date": "9999-01-01"},
            {"date": "2024-02-30"}, {"type": []}, {"firm": "B"},
        ]
        for index, bad in enumerate(invalid_values):
            with self.subTest(bad=bad):
                row = DEPOSIT | {"external_id": f"T{index}"}
                invalid = bad
                if bad:
                    invalid = row.copy()
                    invalid.update(bad)
                self.assertEqual(statuses([invalid, row]), ["rejected", "accepted"])
                self.assertEqual(Entry.objects.get(external_id=row["external_id"]).cents, 1010)
        self.assertEqual(Entry.objects.count(), len(invalid_values))

    def test_history_pages_only_include_the_current_firm(self):
        first = EntryFactory.create(firm="A")
        EntryFactory.create_batch(100, firm="A", client_ref=first.client_ref)
        EntryFactory.create(firm="B", client_ref=first.client_ref)
        url = f"/clients/{first.client_ref}/history"
        page = api().get(url).json()
        self.assertEqual(len(page["entries"]), 100)
        last = api().get(url, {"after": page["next_after"]}).json()
        self.assertEqual(len(last["entries"]), 1)
        self.assertIsNone(last["next_after"])

    def test_retry_does_not_increase_balance(self):
        self.assertEqual(statuses([DEPOSIT, DEPOSIT]), ["accepted", "duplicate"])
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.10")

    def test_reusing_an_id_with_different_details_is_rejected(self):
        post([DEPOSIT])
        changes = {
            "amount": "99",
            "type": "transfer_in",
            "client_ref": "C2",
            "date": "2024-01-02",
        }
        for field, value in changes.items():
            with self.subTest(field=field):
                changed_row = DEPOSIT.copy()
                changed_row[field] = value
                self.assertEqual(statuses([changed_row]), ["rejected"])
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.10")

    def test_balance_before_first_deposit_is_zero(self):
        post([DEPOSIT])
        response = api().get(BALANCE, {"as_of": "2023-12-31"})
        self.assertEqual(response.json()["balance"], "0.00")

    def test_firms_can_reuse_ids_without_sharing_transactions(self):
        post([DEPOSIT])
        self.assertEqual(api("b").get(BALANCE).status_code, 404)
        self.assertEqual(api("b").get(HISTORY).json()["entries"], [])
        pk = Entry.objects.get().pk
        self.assertEqual(api("b").post(f"/transactions/{pk}/reverse").status_code, 404)
        self.assertEqual(statuses([DEPOSIT | {"amount": "1"}], "b"), ["accepted"])
        self.assertEqual(api("b").get(BALANCE).json()["balance"], "1.00")
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.10")

    def test_support_can_only_read_balances(self):
        post([DEPOSIT])
        self.assertEqual(Client().get(BALANCE).status_code, 401)
        self.assertEqual(api("s").get(BALANCE).status_code, 200)
        self.assertEqual(api("s").get(HISTORY).status_code, 403)
        self.assertEqual(post([DEPOSIT], "s").status_code, 403)

    def test_reversing_a_fee_once_preserves_history(self):
        fee_data = DEPOSIT.copy()
        fee_data.update(external_id="T2", type="fee", amount="0.11", date="2024-01-02")
        post([DEPOSIT, fee_data])
        self.assertEqual(api().get(BALANCE).json()["balance"], "9.99")
        self.assertEqual(api().get(BALANCE + "?as_of=2024-01-01").json()["balance"], "10.10")
        fee = Entry.objects.get(kind="fee")
        url = f"/transactions/{fee.pk}/reverse"
        self.assertEqual(api().post(url).status_code, 201)
        self.assertEqual(api().post(url).status_code, 200)
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.10")
        self.assertEqual(api().get(BALANCE + "?as_of=2024-01-02").json()["balance"], "9.99")
        rows = api().get(HISTORY).json()["entries"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[-1]["actor"], "alice")
        self.assertEqual(rows[-1]["reversal_of_id"], fee.pk)
        self.assertEqual(api().post(f"/transactions/{rows[-1]['id']}/reverse").status_code, 409)

    def test_monthly_report_excludes_other_firms_and_next_month(self):
        rows = [DEPOSIT]
        for transaction_type in ("transfer_in", "withdrawal", "fee", "transfer_out"):
            transaction = DEPOSIT.copy()
            transaction.update(external_id=transaction_type, type=transaction_type, amount="1.00")
            rows.append(transaction)

        next_month = DEPOSIT.copy()
        next_month.update(external_id="next", date="2024-02-01")
        rows.append(next_month)
        post(rows)
        post([DEPOSIT], "b")
        url = "/clients/C1/summary?month=2024-01"
        self.assertEqual(api().get(url).json(), {
            "currency": "USD", "inflows_cents": 1110, "outflows_cents": 200,
            "fees_cents": 100, "reversals_cents": 0, "net_cents": 810,
        })
        self.assertEqual(api("s").get(url).status_code, 403)


@patch.dict("os.environ", LEDGER_KEYS=KEYS)
class LedgerEdgeCaseTests(TestCase):
    def test_corrected_row_can_be_retried_with_the_whole_batch(self):
        fee = DEPOSIT.copy()
        fee.update(external_id="F1", type="fee", amount="-0.10")
        self.assertEqual(statuses([DEPOSIT, fee]), ["accepted", "rejected"])

        fee["amount"] = "0.10"
        self.assertEqual(statuses([DEPOSIT, fee]), ["duplicate", "accepted"])
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.00")

    def test_retry_after_reversal_does_not_restore_the_deposit(self):
        post([DEPOSIT])
        original = Entry.objects.get()
        response = api().post(f"/transactions/{original.pk}/reverse")
        self.assertEqual(response.status_code, 201)

        self.assertEqual(statuses([DEPOSIT]), ["duplicate"])
        self.assertEqual(api().get(BALANCE).json()["balance"], "0.00")
        self.assertEqual(Entry.objects.count(), 2)

    def test_support_cannot_reverse_a_deposit_even_with_its_id(self):
        post([DEPOSIT])
        original = Entry.objects.get()
        response = api("s").post(f"/transactions/{original.pk}/reverse")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.10")
        self.assertEqual(Entry.objects.count(), 1)

    def test_oversized_batch_is_rejected_before_any_write(self):
        response = post([DEPOSIT] * 1001)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Entry.objects.exists())

    def test_import_cannot_create_a_reversal_directly(self):
        row = DEPOSIT.copy()
        row["type"] = "reversal"
        self.assertEqual(statuses([row]), ["rejected"])
        self.assertFalse(Entry.objects.exists())

    def test_leap_day_counts_in_february_but_march_first_does_not(self):
        leap_day = DEPOSIT.copy()
        leap_day["date"] = "2024-02-29"
        next_day = DEPOSIT.copy()
        next_day.update(external_id="T2", date="2024-03-01", amount="0.01")
        self.assertEqual(statuses([next_day, leap_day]), ["accepted", "accepted"])

        february = api().get("/clients/C1/summary?month=2024-02")
        self.assertEqual(february.json()["net_cents"], 1010)
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.11")


@patch.dict("os.environ", LEDGER_KEYS=KEYS)
class ConcurrentImportTests(TransactionTestCase):
    def test_simultaneous_retries_create_one_entry(self):
        start = Barrier(2)

        def worker():
            try:
                start.wait(timeout=5)
                return statuses([DEPOSIT])[0]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(worker) for _ in range(2)]
            self.assertEqual(sorted(f.result() for f in futures), ["accepted", "duplicate"])
        self.assertEqual(Entry.objects.count(), 1)
