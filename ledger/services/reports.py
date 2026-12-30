from django.db.models import Sum

from ledger.constants.transactions import HISTORY_PAGE_SIZE
from ledger.enums.transactions import EntryKind
from ledger.models import Entry


def _client_entries(firm, ref):
    return Entry.objects.filter(firm=firm, client_ref=ref)


def balance_cents(firm, ref, day):
    entries = _client_entries(firm, ref)
    if not entries.exists():
        return None
    return entries.filter(effective__lte=day).aggregate(total=Sum("cents", default=0))["total"]


def history_page(firm, ref, after):
    entries = _client_entries(firm, ref).filter(id__gt=after).order_by("id")
    fields = ("id", "external_id", "kind", "cents", "effective", "recorded", "actor", "reversal_of_id")
    # Read one extra row to detect another page without a separate count query.
    rows = list(entries.values(*fields)[:HISTORY_PAGE_SIZE + 1])
    page = rows[:HISTORY_PAGE_SIZE]
    cursor = page[-1]["id"] if len(rows) > HISTORY_PAGE_SIZE else None
    return {"entries": page, "next_after": cursor}


def monthly_totals(firm, ref, start, end):
    entries = _client_entries(firm, ref).filter(effective__gte=start, effective__lt=end)
    totals = dict(entries.values_list("kind").annotate(total=Sum("cents")))
    return {
        "inflows_cents": totals.get(EntryKind.DEPOSIT, 0) + totals.get(EntryKind.TRANSFER_IN, 0),
        "outflows_cents": -totals.get(EntryKind.WITHDRAWAL, 0) - totals.get(EntryKind.TRANSFER_OUT, 0),
        "fees_cents": -totals.get(EntryKind.FEE, 0),
        "reversals_cents": totals.get(EntryKind.REVERSAL, 0),
        "net_cents": sum(totals.values()),
    }
