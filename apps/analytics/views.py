"""Public visit-tracking endpoint for black-diamond.cz."""

from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from apps.booking.bot_detection import is_bot_request

from .visit_tracking import log_site_visit

SUPPORTED_LANGS = frozenset({"cs", "en", "ru", "uk"})

# Maximum accepted length for GET query string to reject oversized abuse requests.
_MAX_QUERY_LEN = 1024


@csrf_exempt
def track_visit(request: HttpRequest) -> HttpResponse:
    """Record a page-view beacon (GET, OPTIONS).

    The browser sends this as a keepalive fetch; it must be CSRF-exempt
    and require no credentials.  OPTIONS is answered for browsers that
    send a preflight (cross-origin iframes, e.g., future Render previews).
    """
    if request.method == "OPTIONS":
        return HttpResponse(status=204)

    if request.method != "GET":
        return HttpResponse(status=405)

    # Reject absurdly large query strings early (before any parsing).
    qs_raw = request.META.get("QUERY_STRING", "")
    if len(qs_raw) > _MAX_QUERY_LEN:
        return HttpResponse(status=400)

    return _handle_track_visit(request)


@require_GET
def _handle_track_visit(request: HttpRequest) -> HttpResponse:
    # Silently drop known bots — still return 204 to avoid retries.
    if is_bot_request(request):
        return HttpResponse(status=204)

    lang = (request.GET.get("lang") or "cs").split("-")[0][:5]
    if lang not in SUPPORTED_LANGS:
        lang = "cs"

    page_path = (request.GET.get("path") or "").strip()[:300]
    if not page_path:
        page_path = (request.META.get("HTTP_REFERER") or "").strip()[:300]

    visit_id = (request.GET.get("visit") or "").strip()[:64]
    session_id = (request.GET.get("session") or "").strip()[:64]

    log_site_visit(
        request,
        page_path=page_path,
        lang=lang,
        visit_id=visit_id,
        session_id=session_id,
    )
    return HttpResponse(status=204)
