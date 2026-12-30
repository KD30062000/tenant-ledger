# Finding your way around the ledger

Start with [API examples](API.md) and match a route in [urls.py](ledger/urls.py) to a handler in [views.py](ledger/views.py). The handler reads HTTP input and builds a JSON response. [auth.py](ledger/auth.py) derives the firm, actor and role from the API key before the handler runs.

## Follow a deposit

1. The bulk view checks the JSON envelope and batch size.
2. [Transaction services](ledger/services/transactions.py) import each row inside one database transaction. [Validators](ledger/validators.py) check fields and convert positive USD strings to signed integer cents.
3. [Entry](ledger/models.py) enforces unique external IDs within a firm. A matching retry is a duplicate. Different details for that ID produce a row error.
4. [Report services](ledger/services/reports.py) scope reads by firm and client. Balances use effective dates. History uses insertion order.

## Changing behavior

- Keep reusable date, money and HTTP helpers in [utils](ledger/utils). Keep ledger rules in validators and services.
- Define named values in [enums](ledger/enums) and limits and import directions in [constants](ledger/constants).
- When adding a transaction kind, check its direction, monthly category and reversal behavior. Reversals are internal entries.
- Pass the authenticated firm explicitly to services. Never accept it from a transaction row.
- Use [factories](ledger/factories.py) for synthetic entries and fixed amounts for exact balance assertions. Run `python manage.py test` before committing.
