from django.db.models import Sum

from ledger.constants.transactions import HISTORY_PAGE_SIZE
from ledger.enums.transactions import EntryKind
from ledger.models import Entry


def _client_entries(firm, client_ref):
    """Client references are unique only within a firm."""
    return Entry.objects.filter(firm=firm, client_ref=client_ref)


def balance_cents(firm, client_ref, balance_date):
    entries = _client_entries(firm, client_ref)
    if not entries.exists():
        return None

    # A known client may have no transactions yet on the requested date.
    past_entries = entries.filter(effective__lte=balance_date)
    result = past_entries.aggregate(total=Sum("cents", default=0))
    return result["total"]


def history_page(firm, client_ref, after):
    entries = _client_entries(firm, client_ref).filter(id__gt=after).order_by("id")
    history = entries.values(
        "id", "external_id", "kind", "cents", "effective",
        "recorded", "actor", "reversal_of_id",
    )

    # One extra row tells us whether another page exists without a count query.
    rows = list(history[:HISTORY_PAGE_SIZE + 1])
    page = rows[:HISTORY_PAGE_SIZE]
    next_cursor = None
    if len(rows) > HISTORY_PAGE_SIZE:
        last_entry = page[-1]
        next_cursor = last_entry["id"]

    return {"entries": page, "next_after": next_cursor}


def monthly_totals(firm, client_ref, month_start, next_month_start):
    entries = _client_entries(firm, client_ref).filter(
        effective__gte=month_start,
        effective__lt=next_month_start,
    )
    grouped_amounts = entries.values_list("kind").annotate(total=Sum("cents"))
    totals = dict(grouped_amounts)

    deposits = totals.get(EntryKind.DEPOSIT, 0)
    incoming_transfers = totals.get(EntryKind.TRANSFER_IN, 0)
    withdrawals = totals.get(EntryKind.WITHDRAWAL, 0)
    outgoing_transfers = totals.get(EntryKind.TRANSFER_OUT, 0)
    fees = totals.get(EntryKind.FEE, 0)
    reversals = totals.get(EntryKind.REVERSAL, 0)

    # Display expenses as positive amounts. Net change uses the signed ledger.
    return {
        "inflows_cents": deposits + incoming_transfers,
        "outflows_cents": -(withdrawals + outgoing_transfers),
        "fees_cents": -fees,
        "reversals_cents": reversals,
        "net_cents": sum(totals.values()),
    }
