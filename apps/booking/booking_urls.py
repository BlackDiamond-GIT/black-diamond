"""Build first-party booking redirect URLs (click tracking before wa.me)."""

from __future__ import annotations

import urllib.parse

from django.urls import reverse


def build_booking_out_url(
    *,
    placement: str,
    therapist_slug: str = "",
    service_slug: str = "",
    duration: str = "",
    page: str = "",
    studio: str = "",
) -> str:
    """Return /booking/out/?placement=…&studio=opletalova|soukenicka for server-side click logging.

    studio='opletalova' → Opletalova (only active studio).
    When studio is omitted or 'soukenicka', the view defaults to 'opletalova'.
    """
    params: dict[str, str] = {"placement": placement}
    if therapist_slug:
        params["therapist"] = therapist_slug
    if service_slug:
        params["service"] = service_slug
    if duration:
        params["duration"] = duration
    if page:
        params["page"] = page[:200]
    if studio:
        params["studio"] = studio
    query = urllib.parse.urlencode(params)
    return f"{reverse('booking:booking_out')}?{query}"


def build_reservation_url(*, placement: str, page: str = "") -> str:
    """Return /cs/rezervace/?placement=… (logged in reservation_redirect)."""
    params: dict[str, str] = {"placement": placement}
    if page:
        params["page"] = page[:200]
    query = urllib.parse.urlencode(params)
    return f"{reverse('reservation_page')}?{query}"
