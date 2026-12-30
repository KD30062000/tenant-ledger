from ledger.enums.transactions import EntryKind

CURRENCY = "USD"
CENTS_PER_DOLLAR = 100
MAX_BATCH_SIZE = 1000
HISTORY_PAGE_SIZE = 100
IMPORT_FIELDS = {"external_id", "client_ref", "type", "currency", "amount", "date"}

# Reversals are created internally and cannot be imported.
IMPORT_DIRECTION = {
    EntryKind.DEPOSIT: 1,
    EntryKind.WITHDRAWAL: -1,
    EntryKind.FEE: -1,
    EntryKind.TRANSFER_IN: 1,
    EntryKind.TRANSFER_OUT: -1,
}
