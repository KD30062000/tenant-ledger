from django.db import transaction
from django.utils import timezone

from ledger.enums.transactions import EntryKind, ImportStatus
from ledger.models import Entry
from ledger.validators import validate_transaction


def process_transaction(firm, actor, row):
    """Accept a new transaction or check whether a retry matches the original."""
    fields = validate_transaction(row)
    entry, created = Entry.objects.get_or_create(
        firm=firm,
        external_id=row["external_id"],
        defaults={**fields, "actor": actor},
    )
    if created:
        return ImportStatus.ACCEPTED

    # A different advisor may retry the same transaction.
    if (
        entry.client_ref != fields["client_ref"]
        or entry.cents != fields["cents"]
        or entry.kind != fields["kind"]
        or entry.effective != fields["effective"]
    ):
        raise ValueError("External ID conflicts with existing entry")

    return ImportStatus.DUPLICATE


@transaction.atomic
def import_batch(firm, actor, rows):
    """Keep valid rows even when another row fails validation."""
    results = []
    for row_number, row in enumerate(rows, start=1):
        try:
            status = process_transaction(firm, actor, row)
            result = {"row": row_number, "status": status}
        except ValueError as error:
            result = {
                "row": row_number,
                "status": ImportStatus.REJECTED,
                "reason": str(error),
            }
        results.append(result)
    return results


@transaction.atomic
def reverse_entry(firm, actor, transaction_id):
    """Offset the original amount today, leaving past balances unchanged."""
    original = Entry.objects.get(firm=firm, pk=transaction_id)
    if original.reversal_of_id:
        raise ValueError("Cannot reverse a reversal")

    return Entry.objects.get_or_create(
        reversal_of=original,
        defaults={
            "firm": firm,
            "actor": actor,
            "kind": EntryKind.REVERSAL,
            "external_id": f"reverse:{transaction_id}",
            "client_ref": original.client_ref,
            "cents": -original.cents,
            "effective": timezone.localdate(),
        },
    )
