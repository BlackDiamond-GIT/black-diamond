"""Phone number constants — single source of truth for all contact numbers.

Owner's decision 2026-12-12: exactly ONE number is allowed on this site, the
Opletalova one. Since 2026-12-14 it is +420 776 599 705 (phone and WhatsApp);
the old Opletalova number was misused. All previous numbers are retired and
must not appear on the site. Hard-coded here; NEVER read from DB, env, admin, or hub API.
"""

# (street label, nine national digits) — single entry.
STUDIOS = (
    ("Opletalova", "776599705"),
)

# Nine-digit nationals of every allowed number.
ALLOWED_NATIONALS = frozenset(national for _label, national in STUDIOS)
# National digits of the first (default) studio.
FIRST_NATIONAL = STUDIOS[0][1]


def phone_display(n: str) -> str:
    """'+420 776 599 705' from '776599705'."""
    return f"+420 {n[:3]} {n[3:6]} {n[6:]}"


def phone_tel(n: str) -> str:
    """'tel:+420776599705' from '776599705'."""
    return f"tel:+420{n}"


def phone_wa(n: str) -> str:
    """'420776599705' from '776599705' (wa.me digit path)."""
    return f"420{n}"


def phone_wa_url(n: str) -> str:
    """'https://wa.me/420776599705' from '776599705'."""
    return f"https://wa.me/420{n}"


# ─── Named constants (backward-compat; built from STUDIOS, never re-typed) ───

_OPL_LABEL, _OPL_NAT = STUDIOS[0]

PHONE_A_LABEL = _OPL_LABEL
PHONE_A_DISPLAY = phone_display(_OPL_NAT)
PHONE_A_TEL = phone_tel(_OPL_NAT)
PHONE_A_WA_DIGITS = phone_wa(_OPL_NAT)
PHONE_A_WA_URL = phone_wa_url(_OPL_NAT)

# ─── Convenience structures for templates ────────────────────────────────────

# Single-entry list for template iteration.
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

# Whitelist — ONLY the Opletalova number is allowed anywhere on site.
ALLOWED_NUMBERS = frozenset(phone_wa(n) for n in ALLOWED_NATIONALS)

# All old and retired numbers are explicitly forbidden — must never appear on site.
FORBIDDEN_NUMBERS = frozenset({
    '420607365598',
    '420777060456',
    '420778622334',
    '420797669633',  # old Opletalova number, misused, retired 2026-12-14
})
