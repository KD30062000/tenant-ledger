import json
import os
from functools import wraps

from .enums.roles import Role
from .utils.responses import error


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
        if request.role != Role.ADVISOR and not (
            request.role == Role.SUPPORT and allow_support
        ):
            return error("Forbidden", 403)
        return view(request, *args, **kwargs)
    return wrapper
