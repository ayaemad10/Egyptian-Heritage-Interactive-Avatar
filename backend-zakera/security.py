"""Security helpers for the Zakera API (added during integration; the RAG code itself is untouched)."""
import hmac
import logging

log = logging.getLogger("zakera.security")

DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


# Dev convenience: any port on localhost / 127.0.0.1 / [::1]. Not a wildcard: remote origins still need ZAKERA_ALLOWED_ORIGINS.
LOOPBACK_REGEX = r'^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$'


def parse_origins(raw: str) -> list[str]:
    """Comma-separated origins -> list. A wildcard is never accepted: list every origin explicitly."""
    out = []
    for o in (raw or "").split(","):
        o = o.strip().rstrip("/")
        if not o:
            continue
        if "*" in o:
            log.warning("CORS origin %r ignored: wildcards are not allowed, list explicit origins", o)
            continue
        out.append(o)
    return out or parse_origins(DEFAULT_ORIGINS)


def check_admin(configured_token: str, provided_token: str) -> tuple[int, str] | None:
    """None when the caller may proceed, otherwise (http_status, message).

    /reindex is admin-only and fails CLOSED: if no ADMIN_TOKEN is configured (missing or empty) the endpoint is
    disabled for everyone instead of being open."""
    if not configured_token or not configured_token.strip():
        return 503, "reindex is disabled: set ADMIN_TOKEN on the server to enable it"
    if not provided_token or not hmac.compare_digest(configured_token.encode(), provided_token.encode()):
        return 401, "unauthorized"
    return None
