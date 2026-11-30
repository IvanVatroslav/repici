from django.conf import settings


def client_ip(request) -> str:
    """Best-effort client IP.

    With NUM_PROXIES=N the Nth address from the right of X-Forwarded-For is
    used (the one our own trusted proxy saw). Otherwise REMOTE_ADDR, because
    X-Forwarded-For can be forged by the client.
    """
    remote = request.META.get("REMOTE_ADDR", "") or "unknown"
    if settings.NUM_PROXIES <= 0:
        return remote
    forwarded = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")]
    forwarded = [p for p in forwarded if p]
    if len(forwarded) >= settings.NUM_PROXIES:
        return forwarded[-settings.NUM_PROXIES]
    return remote
