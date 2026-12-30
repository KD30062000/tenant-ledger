Codex (ChatGPT) interpreted the supplied screenshots, proposed scope, wrote the Django implementation and tests, ran checks and drafted documentation.
Key prompts included “help me understand about the assignement?” and “lets build this using django”.
The screenshots corrected the initial rental-ledger interpretation. The user chose Django over the suggested FastAPI stack.
Codex replaced a function-name permission check with explicit support access and used a single USD ledger instead of assuming currency conversion.
The user requested Django TestCase and TransactionTestCase instead of pytest. Codex migrated the tests and added factory_boy with Faker.
The user requested separate utilities, constants and enums for readability. Codex extracted those modules and split writes from reporting, then reran Django tests.
The follow-up prompt “lets add pytest also” led Codex to enable pytest-django alongside the Django runner and verify both against the same tests.
For the request to simplify code without changing behavior, Codex made retry comparisons explicit and kept the existing model fields and response keys to avoid a migration and API changes.
Asked for more edge cases, Codex wrote and ran tests covering corrected batches, retries after reversal, support permissions, batch size, direct reversal imports and leap-day reporting.
