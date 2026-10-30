"""Phone number constants — single source of truth for all contact numbers.

Owner's decision 2026-10-30: only three numbers are allowed on this site.
Hard-coded here; NEVER read from DB, env, admin, or hub API.
"""

# ─── Allowed numbers ─────────────────────────────────────────────────────────

# MAIN number: used everywhere (header, footer, hero, contact, booking,
# WhatsApp links, JSON-LD, all fallbacks/defaults).
PHONE_MAIN_DISPLAY = '+420 607 365 598'
PHONE_MAIN_TEL = 'tel:+420607365598'
PHONE_MAIN_WA_DIGITS = '420607365598'
PHONE_MAIN_WA_URL = 'https://wa.me/420607365598'

# Studio/branch-only numbers — may appear as per-studio contact; NEVER as WA.
PHONE_STUDIO_A_DISPLAY = '+420 797 669 633'  # noqa: keep — per-studio display only
PHONE_STUDIO_B_DISPLAY = '+420 778 622 334'  # noqa: keep — per-studio display only

# Convenience set for guard tests.
ALLOWED_NUMBERS = frozenset({
    '420607365598',
    '420797669633',
    '420778622334',
})
