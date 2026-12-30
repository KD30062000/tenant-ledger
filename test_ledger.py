import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connections
from django.test import Client

from ledger.models import Entry

pytestmark = pytest.mark.django_db
ROW = dict(external_id="T1", client_ref="C1", type="deposit", currency="USD",
           amount="10.10", date="2024-01-01")
BALANCE = "/clients/C1/balance"
HISTORY = "/clients/C1/history"


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("LEDGER_KEYS", json.dumps({
        "a": ["A", "alice", "advisor"], "b": ["B", "bob", "advisor"],
        "s": ["A", "sam", "support"],
    }))


def api(key="a"):
    return Client(HTTP_X_API_KEY=key)


def post(rows, key="a"):
    return api(key).post("/transactions/bulk", rows, content_type="application/json")


def statuses(rows, key="a"):
    return [r["status"] for r in post(rows, key).json()["results"]]


@pytest.mark.parametrize("bad", [
    {}, None, {"amount": "-1"}, {"amount": "0"}, {"amount": "0.001"},
    {"amount": 1.2}, {"currency": "XYZ"}, {"date": "9999-01-01"},
    {"date": "2024-02-30"}, {"type": []}, {"firm": "B"},
])
def test_partial_batch(bad):
    invalid = ROW | bad if bad else bad
    assert statuses([invalid, ROW]) == ["rejected", "accepted"]
    assert Entry.objects.get().cents == 1010


def test_retry_and_conflict():
    assert statuses([ROW, ROW, ROW | {"amount": "99"}]) == [
        "accepted", "duplicate", "rejected"]
    assert api().get(BALANCE).json()["balance"] == "10.10"


def test_isolation():
    post([ROW])
    assert api("b").get(BALANCE).status_code == 404
    assert api("b").get(HISTORY).json()["entries"] == []
    pk = Entry.objects.get().pk
    assert api("b").post(f"/transactions/{pk}/reverse").status_code == 404
    assert statuses([ROW | {"amount": "1"}], "b") == ["accepted"]
    assert api("b").get(BALANCE).json()["balance"] == "1.00"
    assert api().get(BALANCE).json()["balance"] == "10.10"


def test_permissions():
    post([ROW])
    assert Client().get(BALANCE).status_code == 401
    assert api("s").get(BALANCE).status_code == 200
    assert api("s").get(HISTORY).status_code == 403
    assert post([ROW], "s").status_code == 403


def test_history_and_reversal():
    post([ROW, ROW | dict(external_id="T2", type="fee", amount="0.11", date="2024-01-02")])
    assert api().get(BALANCE).json()["balance"] == "9.99"
    assert api().get(BALANCE + "?as_of=2024-01-01").json()["balance"] == "10.10"
    fee = Entry.objects.get(kind="fee")
    url = f"/transactions/{fee.pk}/reverse"
    assert api().post(url).status_code == 201
    assert api().post(url).status_code == 200
    assert api().get(BALANCE).json()["balance"] == "10.10"
    assert api().get(BALANCE + "?as_of=2024-01-02").json()["balance"] == "9.99"
    rows = api().get(HISTORY).json()["entries"]
    assert len(rows) == 3
    assert rows[-1]["actor"] == "alice"
    assert rows[-1]["reversal_of_id"] == fee.pk
    assert api().post(f"/transactions/{rows[-1]['id']}/reverse").status_code == 409


@pytest.mark.django_db(transaction=True)
def test_concurrent_retry():
    start = Barrier(2)

    def worker():
        try:
            start.wait(timeout=5)
            return statuses([ROW])[0]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        assert sorted(f.result() for f in futures) == ["accepted", "duplicate"]
    assert Entry.objects.count() == 1


def test_monthly_report():
    rows = [ROW | dict(external_id=str(i), type=kind, amount="1.00")
            for i, kind in enumerate(["transfer_in", "withdrawal", "fee", "transfer_out"])]
    post([ROW, *rows, ROW | dict(external_id="next", date="2024-02-01")])
    post([ROW], "b")
    url = "/clients/C1/summary?month=2024-01"
    assert api().get(url).json() == {
        "currency": "USD", "inflows_cents": 1110, "outflows_cents": 200,
        "fees_cents": 100, "reversals_cents": 0, "net_cents": 810,
    }
    assert api("s").get(url).status_code == 403
