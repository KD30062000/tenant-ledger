# Try the ledger
Run these in a second terminal after starting the demo. Replace demo with lookup to try balance-only access.

```sh
base=http://127.0.0.1:8000
key='X-API-Key: demo'
curl -H "$key" -H 'Content-Type: application/json' "$base/transactions/bulk" -d '[
  {"external_id":"d1","client_ref":"C1","type":"deposit","amount":"20.00","currency":"USD","date":"2024-01-01"},
  {"external_id":"f1","client_ref":"C1","type":"fee","amount":"0.75","currency":"USD","date":"2024-01-02"},
  {"external_id":"bad","client_ref":"C1","type":"deposit","amount":"-1","currency":"USD","date":"2024-01-02"}
]'
curl -H "$key" "$base/clients/C1/balance?as_of=2024-01-01"
curl -H "$key" "$base/clients/C1/balance"
curl -H "$key" "$base/clients/C1/summary?month=2024-01"
curl -H "$key" "$base/clients/C1/history"
```

On a fresh database expect two accepted rows and one rejection, then balances of 20.00 and 19.25 USD. Retrying returns two duplicates and the same rejection. History returns signed cents in insertion order. Pass the next_after value as ?after= for the next 100 entries.

To reverse the fee, use its numeric history ID in place of 2 if different.

```sh
curl -X POST -H "$key" "$base/transactions/2/reverse"
curl -H "$key" "$base/clients/C1/balance"
```

The balance returns to 20.00. Repeating the reversal returns the existing reversal. Correct a mistake by reversing it and importing a fresh external ID.

Send 1–1000 rows per batch. IDs allow 1–64 ASCII letters, digits, underscores or hyphens. Use positive decimal strings with up to ten whole digits and two fractional digits. Supported types are deposit, withdrawal, fee, transfer_in and transfer_out. Monthly reports show positive outflow and fee magnitudes, signed reversals and signed net change.

## Optional synthetic data
Run `python manage.py seed_demo` on a local development database. It inserts ten Faker deposits per demo firm. Running it again skips existing IDs. With the demo key, try `curl -H "$key" "$base/clients/DEMO1/history"` to see only Northbridge's deposits.
