import json

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .auth import authenticated
from .constants.transactions import CURRENCY, MAX_BATCH_SIZE
from .models import Entry
from .services import reports, transactions
from .utils.dates import get_month_date_range, parse_date
from .utils.money import format_balance_in_dollars
from .utils.responses import error


@require_POST
@authenticated()
def bulk_create_transactions(request):
    try:
        rows = json.loads(request.body)
    except (ValueError, RecursionError):
        return error("Invalid JSON")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_BATCH_SIZE:
        return error(f"Expected 1 to {MAX_BATCH_SIZE} rows")
    results = transactions.import_batch(request.firm, request.actor, rows)
    return JsonResponse({"results": results})


@require_GET
@authenticated(allow_support=True)
def get_client_balance(request, client_ref):
    as_of_date = request.GET.get("as_of")
    if as_of_date is None:
        balance_date = timezone.localdate()
    else:
        try:
            balance_date = parse_date(as_of_date)
        except ValueError as exc:
            return error(str(exc))

    total = reports.balance_cents(request.firm, client_ref, balance_date)
    if total is None:
        return error("Unknown client", 404)
    return JsonResponse({
        "client_ref": client_ref,
        "as_of": balance_date,
        "currency": CURRENCY,
        "balance": format_balance_in_dollars(total),
    })


@require_GET
@authenticated()
def get_transaction_history(request, client_ref):
    try:
        after = int(request.GET.get("after", "0"))
    except ValueError:
        return error("Invalid cursor")
    page = reports.history_page(request.firm, client_ref, after)
    return JsonResponse({"currency": CURRENCY, **page})


@require_POST
@authenticated()
def reverse_transaction(request, transaction_id):
    try:
        entry, created = transactions.reverse_entry(request.firm, request.actor, transaction_id)
    except Entry.DoesNotExist:
        return error("Unknown transaction", 404)
    except ValueError as exc:
        return error(str(exc), 409)
    return JsonResponse({"id": entry.id, "created": created}, status=201 if created else 200)


@require_GET
@authenticated()
def get_monthly_summary(request, client_ref):
    try:
        start, end = get_month_date_range(request.GET.get("month", ""))
    except ValueError:
        return error("Expected current or past month YYYY-MM")
    totals = reports.monthly_totals(request.firm, client_ref, start, end)
    return JsonResponse({"currency": CURRENCY, **totals})
