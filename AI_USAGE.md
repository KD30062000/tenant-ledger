# AI usage

I used Codex (ChatGPT) to interpret the brief, generate Django code and tests, run checks, and draft documentation.

## Understanding the assignment

I reviewed the assignment and the code to understand how the ledger works. I asked Codex for a high-level design and a short walkthrough of how a transaction moves through the system.

Each advisory firm shares the same Django service and SQLite database. The API key identifies the firm and the user's role. For a bulk import, the service checks each row, records valid transactions, and reports duplicates and errors separately.

Request flow: API key check → row validation → duplicate check and database write → result for each row.

## My prompts and decisions

- “help me understand about the assignement?” The screenshots clarified that tenants are advisory firms. The initial AI interpretation assumed rental accounts.
- “lets build this using django” I chose Django over the suggested FastAPI stack.
- I requested Django test cases with factory_boy and Faker, then asked to “add pytest also”. Both runners now use the same tests.
- I asked for separate utilities, constants and enums, and preferred explicit field comparisons over dynamic attribute lookups. The refactor kept the existing database fields and API responses.

## Additional testing

At my request, Codex added six automated tests covering corrected batch retries, retries after reversal, support permissions, oversized batches, direct reversal imports and leap-day reporting. All six passed with both Django and pytest.

## Manual testing

I also tested the API manually. Two examples of what to check are:

- Submit a $10.10 deposit twice with the same transaction ID. The second submission should return `duplicate`, and the balance should increase only once.
- Reverse that deposit and retry the original request. The balance should stay at its starting value.
