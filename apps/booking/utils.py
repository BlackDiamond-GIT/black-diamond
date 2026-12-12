"""WhatsApp URL builder utility."""

from __future__ import annotations

import urllib.parse

from django.utils.translation import get_language

from apps.core.phone_constants import PHONE_A_WA_DIGITS


def build_whatsapp_url(
    therapist_name: str = "",
    service_name: str = "",
    duration: str = "",
    lang: str | None = None,
    studio: str = "opletalova",
) -> str:
    """Build wa.me URL with pre-filled booking message.

    Owner's decision 2026-12-12: only the Opletalova number is used.
    The studio parameter is accepted for backward compatibility but always
    resolves to the Opletalova number.
    """
    number = PHONE_A_WA_DIGITS

    if not lang:
        lang = get_language() or "cs"

    # Build message
    parts = []
    if therapist_name:
        parts.append(f"Therapist: {therapist_name}")
    if service_name:
        parts.append(f"Service: {service_name}")
    if duration:
        parts.append(f"Duration: {duration} min")

    message = "Hello, I would like to book:\n" + "\n".join(parts) if parts else ""

    if lang == "cs":
        message = "Dobrý den, rád/a bych zarezervoval/a:\n" + "\n".join(parts) if parts else ""
    elif lang == "ru":
        message = "Здравствуйте, хочу записаться:\n" + "\n".join(parts) if parts else ""

    encoded = urllib.parse.quote(message)
    return f"https://wa.me/{number}?text={encoded}"
