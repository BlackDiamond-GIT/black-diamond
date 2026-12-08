"""Phone number constants — single source of truth for all contact numbers.

Owner's decision 2026-12-08: exactly two numbers are allowed on this site.
Hard-coded here; NEVER read from DB, env, admin, or hub API.
The concept of a single MAIN number is removed.
"""

# (street label, nine national digits) — Opletalova first (owner's decision).
STUDIOS = (
    ("Opletalova", "797669633"),
    ("Soukenická", "778622334"),
)

# Nine-digit nationals of every allowed number.
ALLOWED_NATIONALS = frozenset(national for _label, national in STUDIOS)
# National digits of the first (default) studio.
FIRST_NATIONAL = STUDIOS[0][1]


def phone_display(n: str) -> str:
    """'+420 797 669 633' from '797669633'."""
    return f"+420 {n[:3]} {n[3:6]} {n[6:]}"


def phone_tel(n: str) -> str:
    """'tel:+420797669633' from '797669633'."""
    return f"tel:+420{n}"


def phone_wa(n: str) -> str:
    """'420797669633' from '797669633' (wa.me digit path)."""
    return f"420{n}"


def phone_wa_url(n: str) -> str:
    """'https://wa.me/420797669633' from '797669633'."""
    return f"https://wa.me/420{n}"


# ─── Named constants (backward-compat; built from STUDIOS, never re-typed) ───

_OPL_LABEL, _OPL_NAT = STUDIOS[0]
_SOU_LABEL, _SOU_NAT = STUDIOS[1]

PHONE_A_LABEL = _OPL_LABEL
PHONE_A_DISPLAY = phone_display(_OPL_NAT)
PHONE_A_TEL = phone_tel(_OPL_NAT)
PHONE_A_WA_DIGITS = phone_wa(_OPL_NAT)
PHONE_A_WA_URL = phone_wa_url(_OPL_NAT)

PHONE_B_LABEL = _SOU_LABEL
PHONE_B_DISPLAY = phone_display(_SOU_NAT)
PHONE_B_TEL = phone_tel(_SOU_NAT)
PHONE_B_WA_DIGITS = phone_wa(_SOU_NAT)
PHONE_B_WA_URL = phone_wa_url(_SOU_NAT)

# ─── Convenience structures for templates ────────────────────────────────────

# Ordered list: Opletalova first, Soukenická second (owner's decision).
STUDIO_PHONES = [
    {
        'label': label,
        'display': phone_display(national),
        'tel': phone_tel(national),
        'wa_digits': phone_wa(national),
        'wa_url': phone_wa_url(national),
        'studio': label.lower(),
    }
    for label, national in STUDIOS
]

# ─── Guard constants ──────────────────────────────────────────────────────────

# Whitelist — ONLY these two are allowed anywhere on site.
# Use ALLOWED_NATIONALS (nine digits) for phone_scrub; ALLOWED_NUMBERS (with 420
# prefix) is kept for the legacy file scanner in guard tests.
ALLOWED_NUMBERS = frozenset(phone_wa(n) for n in ALLOWED_NATIONALS)

# The old MAIN numbers are explicitly forbidden.
FORBIDDEN_NUMBERS = frozenset({
    '420607365598',
    '420777060456',
})
