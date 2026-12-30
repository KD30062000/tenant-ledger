import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from unittest.mock import patch
from django.db import connections
from django.test import Client, TestCase, TransactionTestCase

from ledger.models import Entry

from ledger.factories import EntryFactory

ROW = dict(external_id="T1", client_ref="C1", type="deposit", currency="USD",
           amount="10.10", date="2024-01-01")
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
    return [r["status"] for r in post(rows, key).json()["results"]]


@patch.dict("os.environ", LEDGER_KEYS=KEYS)
class LedgerTests(TestCase):
    def test_partial_batch(self):
        invalid_values = [
            {}, None, {"amount": "-1"}, {"amount": "0"}, {"amount": "0.001"},
            {"amount": 1.2}, {"currency": "XYZ"}, {"date": "9999-01-01"},
            {"date": "2024-02-30"}, {"type": []}, {"firm": "B"},
        ]
        for index, bad in enumerate(invalid_values):
            with self.subTest(bad=bad):
                row = ROW | {"external_id": f"T{index}"}
                invalid = row | bad if bad else bad
                self.assertEqual(statuses([invalid, row]), ["rejected", "accepted"])
                self.assertEqual(Entry.objects.get(external_id=row["external_id"]).cents, 1010)
        self.assertEqual(Entry.objects.count(), len(invalid_values))

    def test_factory_history_pagination(self):
        first = EntryFactory.create(firm="A")
        EntryFactory.create_batch(100, firm="A", client_ref=first.client_ref)
        EntryFactory.create(firm="B", client_ref=first.client_ref)
        url = f"/clients/{first.client_ref}/history"
        page = api().get(url).json()
        self.assertEqual(len(page["entries"]), 100)
        last = api().get(url, {"after": page["next_after"]}).json()
        self.assertEqual(len(last["entries"]), 1)
        self.assertIsNone(last["next_after"])

    def test_retry_and_conflict(self):
        self.assertEqual(statuses([ROW, ROW, ROW | {"amount": "99"}]), [
            "accepted", "duplicate", "rejected"])
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.10")


    def test_isolation(self):
        post([ROW])
        self.assertEqual(api("b").get(BALANCE).status_code, 404)
        self.assertEqual(api("b").get(HISTORY).json()["entries"], [])
        pk = Entry.objects.get().pk
        self.assertEqual(api("b").post(f"/transactions/{pk}/reverse").status_code, 404)
        self.assertEqual(statuses([ROW | {"amount": "1"}], "b"), ["accepted"])
        self.assertEqual(api("b").get(BALANCE).json()["balance"], "1.00")
        self.assertEqual(api().get(BALANCE).json()["balance"], "10.10")


    def test_permissions(self):
        post([ROW])
        self.assertEqual(Client().get(BALANCE).status_code, 401)
        self.assertEqual(api("s").get(BALANCE).status_code, 200)
        self.assertEqual(api("s").get(HISTORY).status_code, 403)
        self.assertEqual(post([ROW], "s").status_code, 403)


    def test_history_and_reversal(self):
        post([ROW, ROW | dict(external_id="T2", type="fee", amount="0.11", date="2024-01-02")])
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


    def test_monthly_report(self):
        rows = [ROW | dict(external_id=str(i), type=kind, amount="1.00")
                for i, kind in enumerate(["transfer_in", "withdrawal", "fee", "transfer_out"])]
        post([ROW, *rows, ROW | dict(external_id="next", date="2024-02-01")])
        post([ROW], "b")
        url = "/clients/C1/summary?month=2024-01"
        self.assertEqual(api().get(url).json(), {
            "currency": "USD", "inflows_cents": 1110, "outflows_cents": 200,
            "fees_cents": 100, "reversals_cents": 0, "net_cents": 810,
        })
        self.assertEqual(api("s").get(url).status_code, 403)


@patch.dict("os.environ", LEDGER_KEYS=KEYS)
class ConcurrentImportTests(TransactionTestCase):
    def test_concurrent_retry(self):
        start = Barrier(2)

        def worker():
            try:
                start.wait(timeout=5)
                return statuses([ROW])[0]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(worker) for _ in range(2)]
            self.assertEqual(sorted(f.result() for f in futures), ["accepted", "duplicate"])
        self.assertEqual(Entry.objects.count(), 1)
