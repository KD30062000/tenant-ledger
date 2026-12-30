# AI usage

I used Codex (ChatGPT) to interpret the brief, generate Django code and tests, run checks, and draft documentation.

## My prompts and decisions

- “help me understand about the assignement?” The screenshots clarified that tenants are advisory firms. The initial AI interpretation assumed rental accounts.
- “lets build this using django” I chose Django over the suggested FastAPI stack.
- I requested Django test cases with factory_boy and Faker, then asked to “add pytest also”. Both runners now use the same tests.
- I asked for separate utilities, constants and enums, and preferred explicit field comparisons over dynamic attribute lookups. The refactor kept the existing database fields and API responses.

## Additional testing

I asked for more edge cases around the ledger. With Codex’s help, six tests were added and verified with both Django and pytest. They cover corrected batch retries, retries after reversal, support permissions, oversized batches, direct reversal imports and leap-day reporting.
