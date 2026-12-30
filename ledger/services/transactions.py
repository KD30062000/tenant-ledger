from django.db import transaction
from django.utils import timezone

from ledger.enums.transactions import EntryKind, ImportStatus
from ledger.models import Entry
from ledger.validators import validate_row


def _import_row(firm, actor, row):
    fields = validate_row(row)
    entry, created = Entry.objects.get_or_create(
        firm=firm, external_id=row["external_id"],
        defaults={**fields, "actor": actor},
    )
    if created:
        return ImportStatus.ACCEPTED
    if any(getattr(entry, k) != v for k, v in fields.items()):
        raise ValueError("External ID conflicts with existing entry")
    return ImportStatus.DUPLICATE


@transaction.atomic
def import_batch(firm, actor, rows):
    """Keep valid rows, reporting validation errors at their original positions."""
    results = []
    for number, row in enumerate(rows, 1):
        try:
            status = _import_row(firm, actor, row)
            results.append({"row": number, "status": status})
        except ValueError as exc:
            results.append({
                "row": number, "status": ImportStatus.REJECTED, "reason": str(exc)
            })
    return results


@transaction.atomic
def reverse_entry(firm, actor, pk):
    original = Entry.objects.get(firm=firm, pk=pk)
    if original.reversal_of_id:
        raise ValueError("Cannot reverse a reversal")
    return Entry.objects.get_or_create(
        reversal_of=original,
        defaults={
            "firm": firm,
            "actor": actor,
            "kind": EntryKind.REVERSAL,
            "external_id": f"reverse:{pk}",
            "client_ref": original.client_ref,
            "cents": -original.cents,
            "effective": timezone.localdate(),
        },
    )
