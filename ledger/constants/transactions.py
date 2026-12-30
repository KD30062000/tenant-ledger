from ledger.enums.transactions import EntryKind

CURRENCY = "USD"
CENTS_PER_DOLLAR = 100
MAX_BATCH_SIZE = 1000
HISTORY_PAGE_SIZE = 100
IMPORT_FIELDS = {"external_id", "client_ref", "type", "currency", "amount", "date"}

# Reversals are created internally and cannot be imported.
INFLOW_TYPES = {EntryKind.DEPOSIT, EntryKind.TRANSFER_IN}
OUTFLOW_TYPES = {EntryKind.WITHDRAWAL, EntryKind.FEE, EntryKind.TRANSFER_OUT}
IMPORT_TYPES = INFLOW_TYPES | OUTFLOW_TYPES
