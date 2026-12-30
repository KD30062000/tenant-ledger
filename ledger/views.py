import json
import os
import re
from datetime import date
from decimal import Decimal
from functools import wraps

from django.db import transaction
from django.db.models import Sum
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import Entry

DIRECTION = {"deposit": 1, "withdrawal": -1, "fee": -1,
             "transfer_in": 1, "transfer_out": -1}


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def authenticated(view=None, *, allow_support=False):
    if view is None:
        return lambda fn: authenticated(fn, allow_support=allow_support)

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        # Server-configured API keys map to [firm, actor, role].
        keys = json.loads(os.environ.get("LEDGER_KEYS", "{}"))
        key = request.headers.get("X-API-Key")
        if not key or key not in keys:
            return error("Invalid API key", 401)
        request.firm, request.actor, request.role = keys[key]
        if request.role != "advisor" and not (
            request.role == "support" and allow_support
        ):
            return error("Forbidden", 403)
        request.entries = Entry.objects.filter(firm=request.firm)
        return view(request, *args, **kwargs)
    return wrapper


def parse_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected YYYY-MM-DD")
    day = date.fromisoformat(value)
    if day > timezone.localdate():
        raise ValueError("Future date")
    return day


def validate(row):
    if not isinstance(row, dict) or set(row) != {
        "external_id", "client_ref", "type", "currency", "amount", "date"
    }:
        raise ValueError("Missing or unexpected fields")
    for field in ("external_id", "client_ref"):
        if not isinstance(row[field], str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", row[field]):
            raise ValueError(f"Invalid {field}")
    kind = row["type"]
    if not isinstance(kind, str) or kind not in DIRECTION:
        raise ValueError("Invalid type")
    if row["currency"] != "USD":
        raise ValueError("Only USD supported")
    amount = row["amount"]
    if not isinstance(amount, str) or not re.fullmatch(r"[0-9]{1,10}(\.[0-9]{1,2})?", amount):
        raise ValueError("Expected USD decimal string with up to two decimal places")
    cents = int(Decimal(amount) * 100)
    if cents <= 0:
        raise ValueError("Amount must be positive")
    return dict(client_ref=row["client_ref"], kind=kind, cents=cents * DIRECTION[kind],
                effective=parse_date(row["date"]))


def ingest(request, row):
    fields = validate(row)
    entry, created = Entry.objects.get_or_create(
        firm=request.firm, external_id=row["external_id"],
        defaults={**fields, "actor": request.actor},
    )
    if created:
        return "accepted"
    if any(getattr(entry, k) != v for k, v in fields.items()):
        raise ValueError("External ID conflicts with existing entry")
    return "duplicate"


@require_POST
@authenticated
def bulk(request):
    try:
        rows = json.loads(request.body)
    except (ValueError, RecursionError):
        return error("Invalid JSON")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 1000:
        return error("Expected 1 to 1000 rows")
    results = []
    with transaction.atomic():
        for number, row in enumerate(rows, 1):
            try:
                results.append({"row": number, "status": ingest(request, row)})
            except ValueError as exc:
                results.append({"row": number, "status": "rejected", "reason": str(exc)})
    return JsonResponse({"results": results})


@require_GET
@authenticated(allow_support=True)
def balance(request, ref):
    try:
        day = parse_date(request.GET.get("as_of", timezone.localdate().isoformat()))
    except ValueError as exc:
        return error(str(exc))
    entries = request.entries.filter(client_ref=ref)
    if not entries.exists():
        return error("Unknown client", 404)
    total = entries.filter(effective__lte=day).aggregate(total=Sum("cents", default=0))["total"]
    return JsonResponse({"client_ref": ref, "as_of": day, "currency": "USD",
                         "balance": format(Decimal(total) / 100, ".2f")})


@require_GET
@authenticated
def history(request, ref):
    try:
        after = int(request.GET.get("after", "0"))
    except ValueError:
        return error("Invalid cursor")
    entries = request.entries.filter(client_ref=ref, id__gt=after).order_by("id")
    rows = list(entries.values("id", "external_id", "kind", "cents", "effective",
                               "recorded", "actor", "reversal_of_id")[:101])
    return JsonResponse({"currency": "USD", "entries": rows[:100],
                         "next_after": rows[99]["id"] if len(rows) > 100 else None})


@require_POST
@authenticated
@transaction.atomic
def reverse(request, pk):
    original = request.entries.filter(pk=pk).first()
    if original is None:
        return error("Unknown transaction", 404)
    if original.reversal_of_id:
        return error("Cannot reverse a reversal", 409)
    # Colon is reserved for internal IDs and cannot appear in imports.
    entry, created = Entry.objects.get_or_create(
        reversal_of=original,
        defaults=dict(firm=request.firm, actor=request.actor, kind="reversal",
                      external_id=f"reverse:{pk}", client_ref=original.client_ref,
                      cents=-original.cents, effective=timezone.localdate()),
    )
    return JsonResponse({"id": entry.id, "created": created}, status=201 if created else 200)


@require_GET
@authenticated
def summary(request, ref):
    try:
        start = parse_date(request.GET.get("month", "") + "-01")
    except ValueError:
        return error("Expected current or past month YYYY-MM")
    end = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    entries = request.entries.filter(client_ref=ref, effective__gte=start, effective__lt=end)
    totals = dict(entries.values_list("kind").annotate(total=Sum("cents")))
    return JsonResponse({
        "currency": "USD",
        "inflows_cents": totals.get("deposit", 0) + totals.get("transfer_in", 0),
        "outflows_cents": -totals.get("withdrawal", 0) - totals.get("transfer_out", 0),
        "fees_cents": -totals.get("fee", 0),
        "reversals_cents": totals.get("reversal", 0),
        "net_cents": sum(totals.values()),
    })
