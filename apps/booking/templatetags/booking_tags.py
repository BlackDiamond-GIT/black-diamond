"""Template tags for booking redirect URLs and WhatsApp links."""

from __future__ import annotations

from django import template

from apps.booking.booking_urls import build_booking_out_url, build_reservation_url
from apps.core.phone_constants import (
    PHONE_A_DISPLAY, PHONE_A_LABEL,
)

register = template.Library()


def _page_from_context(context: dict) -> str:
    request = context.get("request")
    if request is not None:
        return request.path or ""
    return ""


@register.simple_tag(takes_context=True)
def whatsapp_link(
    context: dict,
    therapist: object | None = None,
    service: object | None = None,
    duration: str = "",
    placement: str = "unknown",
) -> str:
    therapist_slug = getattr(therapist, "slug", "") if therapist else ""
    service_slug = getattr(service, "slug", "") if service else ""
    return build_booking_out_url(
        placement=placement,
        therapist_slug=str(therapist_slug),
        service_slug=str(service_slug),
        duration=duration,
        page=_page_from_context(context),
    )


@register.simple_tag(takes_context=True)
def booking_out_link(
    context: dict,
    placement: str,
    therapist: object | None = None,
    service: object | None = None,
    duration: str = "",
) -> str:
    therapist_slug = getattr(therapist, "slug", "") if therapist else ""
    service_slug = getattr(service, "slug", "") if service else ""
    return build_booking_out_url(
        placement=placement,
        therapist_slug=str(therapist_slug),
        service_slug=str(service_slug),
        duration=duration,
        page=_page_from_context(context),
    )


@register.simple_tag(takes_context=True)
def whatsapp_url(context: dict, placement: str = "unknown") -> str:
    return build_booking_out_url(placement=placement, page=_page_from_context(context))


@register.simple_tag(takes_context=True)
def reservation_link(context: dict, placement: str) -> str:
    return build_reservation_url(placement=placement, page=_page_from_context(context))


@register.simple_tag(takes_context=True)
def booking_out_url_a(context: dict, placement: str = "unknown") -> str:
    """Return booking_out URL for the Opletalova studio (the only studio)."""
    return build_booking_out_url(
        placement=placement,
        page=_page_from_context(context),
        studio="opletalova",
    )


@register.simple_tag(takes_context=True)
def booking_out_url_b(context: dict, placement: str = "unknown") -> str:
    """Retained for template backward-compat. Routes to Opletalova (only active studio)."""
    return build_booking_out_url(
        placement=placement,
        page=_page_from_context(context),
        studio="opletalova",
    )
