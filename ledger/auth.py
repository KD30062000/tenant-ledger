import json
import os
from functools import wraps

from .enums.roles import Role
from .utils.responses import error


def authenticated(*, allow_support=False):
    """Require an advisor key unless this view also allows support staff."""
    def decorate(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            credentials = json.loads(os.environ.get("LEDGER_KEYS", "{}"))
            api_key = request.headers.get("X-API-Key")
            if not api_key or api_key not in credentials:
                return error("Invalid API key", 401)

            # Only the server's key mapping determines the caller's firm.
            request.firm, request.actor, request.role = credentials[api_key]
            if request.role == Role.SUPPORT:
                if not allow_support:
                    return error("Forbidden", 403)
            elif request.role != Role.ADVISOR:
                return error("Forbidden", 403)

            return view(request, *args, **kwargs)

        return wrapper

    return decorate
