"""Server-side site visit logging (page enter)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.core.cache import cache

if TYPE_CHECKING:
    from django.http import HttpRequest

from apps.booking.bot_detection import (
    client_fingerprint,
    ip_only_hash_from_request,
    is_bot_request,
)

from .models import SiteVisit

_DEDUP_SECONDS = 300
_CACHE_PREFIX = "bd_site_visit_dedup:"

# Simple per-IP rate limit: at most 120 requests per minute.
_RATE_PREFIX = "bd_visit_rate:"
_RATE_MAX = 120
_RATE_WINDOW = 60


def _is_duplicate(visit_id: str) -> bool:
    if not visit_id:
        return False
    key = f"{_CACHE_PREFIX}{visit_id}"
    if cache.get(key):
        return True
    cache.set(key, 1, timeout=_DEDUP_SECONDS)
    return False


def _is_rate_limited(request: "HttpRequest") -> bool:
    from apps.booking.bot_detection import client_ip

    ip = client_ip(request)
    if not ip:
        return False
    key = f"{_RATE_PREFIX}{ip}"
    count = cache.get(key, 0)
    if count >= _RATE_MAX:
        return True
    cache.set(key, count + 1, timeout=_RATE_WINDOW)
    return False


def log_site_visit(
    request: "HttpRequest",
    *,
    page_path: str,
    lang: str,
    visit_id: str,
    session_id: str,
) -> bool:
    """Create one SiteVisit row. Returns False when deduplicated or rate-limited."""
    if _is_duplicate(visit_id):
        return False
    if _is_rate_limited(request):
        return False

    ip_only_hash = ip_only_hash_from_request(request)
    SiteVisit.objects.create(
        page_path=(page_path or "")[:300],
        lang=(lang or "cs").split("-")[0][:5],
        visit_id=(visit_id or "")[:64],
        session_id=(session_id or "")[:64],
        ip_hash=client_fingerprint(request)[:64],
        ip_only_hash=ip_only_hash,
        is_bot=is_bot_request(request),
    )
    return True
