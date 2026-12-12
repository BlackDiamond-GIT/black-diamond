"""Opletalova only — stored data cleanup (owner's decision 2026-12-12).

The site may now show exactly ONE phone number:
  +420 797 669 633 (Opletalova)

The Soukenická number +420 778 622 334 is retired and must disappear from all
stored data, DB columns and copy.

What this migration does
------------------------
1. SiteSettings phone columns:
   - phone_primary, rotation_phone_1, rotation_phone_2, rotation_phone_3,
     location_phone_1 → '+420 797 669 633'
   - whatsapp_number → '420797669633'
   - location_phone_2 → '' (retired)
2. Branch.phone that is not the Opletalova number → '' (emptied)
3. Text columns of every content model: the pair "797 … (Opletalova) / 778 …
   (Soukenická)" collapses to the Opletalova number; any remaining 778 number
   is replaced with the Opletalova one, format kept.

Customer data (contact requests, appointments, click logs) is left alone.

Idempotent: a second run changes nothing.
Reverse: no-op. Rolling back would re-expose a retired number.
"""

from __future__ import annotations

import re
from collections import Counter

from django.db import migrations

# Frozen here: a migration must keep doing what it did when it ran.
_KEEP = "797669633"
_KEEP_DISPLAY = "+420 797 669 633"
_KEEP_WHATSAPP = "420797669633"
_RETIRED = "778622334"

# Frozen regex for Czech phone numbers (same as phone_scrub.PHONE_RE on this date).
_SEP = r"(?:[   .\-]|&nbsp;|&#160;)"
_NOT_AFTER = r"(?<!\d[   .,\-])(?<!\d&nbsp;)(?<!\d&#160;)"
_PHONE_RE = re.compile(
    r"(?=[+\d])"
    r"(?<![\w+])"
    rf"(?P<prefix>\+420{_SEP}?|{_NOT_AFTER}(?:00)?420{_SEP}?|{_NOT_AFTER})"
    rf"(?P<a>[2-9]\d\d)(?P<s1>{_SEP}?)(?P<b>\d{{3}})(?P<s2>{_SEP}?)(?P<c>\d{{3}})"
    rf"(?!\w|{_SEP}\d|\.[A-Za-z])"
)
_PHONE_CONTEXTS = ("tel:", "callto:", "wa.me/", "phone=")

_WS = r"(?:\s|&nbsp;|&#160;)"
_SOU = r"Soukeni(?:ck[aá]|ck&aacute;|ck&#225;)"

def _national(value):
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 14 and digits.startswith("00420"):
        digits = digits[5:]
    elif len(digits) == 12 and digits.startswith("420"):
        digits = digits[3:]
    return digits if len(digits) == 9 else ""


def _context_is_phone(text, start):
    return text[max(0, start - 8): start].lower().endswith(_PHONE_CONTEXTS)


def _is_phone(text, match):
    return bool(
        match["prefix"] or (match["s1"] and match["s2"])
        or _context_is_phone(text, match.start())
    )


def _digits(match):
    return match["a"] + match["b"] + match["c"]


def _in_format(match):
    return f"{match['prefix']}{_KEEP[:3]}{match['s1']}{_KEEP[3:6]}{match['s2']}{_KEEP[6:]}"


def _number(national):
    a, b, c = national[:3], national[3:6], national[6:]
    return rf"(?<![\w+])(?:\+420{_SEP}?|(?:00)?420{_SEP}?)?{a}{_SEP}?{b}{_SEP}?{c}(?!\w|{_SEP}\d)"


_KEEP_RE = re.compile(_number(_KEEP))
_RETIRED_RE = re.compile(_number(_RETIRED))

# "+420 797 669 633 (Opletalova) / +420 778 622 334 (Soukenická)" → first number only
_BOTH_RE = re.compile(
    rf"(?P<keep>{_number(_KEEP)}){_WS}*\({_WS}*Opletalova{_WS}*\)"
    rf"{_WS}*/{_WS}*{_number(_RETIRED)}{_WS}*\({_WS}*{_SOU}{_WS}*\)",
    re.I,
)
# Remove a lonely "(Soukenická)" label after the keep number
_RETIRED_LABEL_AFTER_RE = re.compile(
    rf"(?P<keep>{_number(_KEEP)}){_WS}*\({_WS}*{_SOU}{_WS}*\)", re.I,
)
# Two consecutive <a> links: first to 797, second to 778
_ONE_LINK = r"<a\b[^>]*>(?:(?!<a\b|</a\s*>).)*</a\s*>"
_LINK_PAIR_RE = re.compile(
    rf"(?P<first>{_ONE_LINK}){_WS}*/{_WS}*(?P<second>{_ONE_LINK})", re.I | re.S
)
_ANCHOR_RE = re.compile(r"(?P<open><a\b[^>]*>)(?P<inner>.*?)(?P<close></a\s*>)", re.I | re.S)
_HREF_RE = re.compile(r"""\bhref\s*=\s*(?P<q>["'])(?P<href>.*?)(?P=q)""", re.I | re.S)
_PHONE_HREF_RE = re.compile(
    r"^\s*(?:tel:|callto:|(?:https?:)?//(?:www\.)?(?:wa\.me/|api\.whatsapp\.com/send/?\?))", re.I
)
_LABEL_AFTER_RE = re.compile(
    rf"(?<=[^\s(]){_WS}*\({_WS}*Opletalova{_WS}*\)", re.I,
)


def _collapse_link_pair(match):
    first, second = match["first"], match["second"]
    if _KEEP_RE.search(first) is None or _RETIRED_RE.search(second) is None:
        return match.group(0)
    if _RETIRED_RE.search(first) is not None or _KEEP_RE.search(second) is not None:
        return match.group(0)
    anchor = _ANCHOR_RE.match(first)
    if anchor is None:
        return match.group(0)
    inner = _LABEL_AFTER_RE.sub("", anchor["inner"])
    return anchor["open"] + inner + anchor["close"]


def _set_numbers(text):
    def _replace(match):
        if not _is_phone(text, match) or _digits(match) == _KEEP:
            return match.group(0)
        return _in_format(match)
    return _PHONE_RE.sub(_replace, text)


def _rewrite_anchor(match):
    whole, opening, inner = match.group(0), match["open"], match["inner"]
    href = _HREF_RE.search(opening)
    if href is None or not _PHONE_HREF_RE.match(href["href"]):
        return whole
    if not _RETIRED_RE.search(whole):
        return whole
    return _set_numbers(opening) + _set_numbers(inner) + match["close"]


def _scrub_copy(text):
    if _RETIRED not in re.sub(r"\D", "", text):
        return text
    text = _BOTH_RE.sub(lambda m: m["keep"], text)
    text = _LINK_PAIR_RE.sub(_collapse_link_pair, text)
    text = _ANCHOR_RE.sub(_rewrite_anchor, text)
    text = _set_numbers(text)
    return _RETIRED_LABEL_AFTER_RE.sub(lambda m: m["keep"], text)


_CONTENT_MODELS = (
    ("core", "SiteSettings"),
    ("core", "ContentPage"),
    ("core", "InteriorImage"),
    ("core", "GuestReview"),
    ("core", "EtiquetteRule"),
    ("branches", "Branch"),
    ("services", "Service"),
    ("therapists", "Therapist"),
    ("schedule", "ScheduleEntry"),
    ("blog", "BlogPost"),
    ("faq", "FAQ"),
    ("booking", "WhatsAppTemplate"),
)
_SKIP_FIELDS = frozenset({
    "language_code", "whatsapp_key", "icon", "public_id", "format",
    "google_review_id", "static_path", "category", "page_key", "service_key",
    "code", "flag_emoji", "shift_type", "gallery_urls", "maps_embed_url",
    "maps_embed_url_2", "phone", "phone_primary", "phone_secondary",
    "whatsapp_number", "rotation_phone_1", "rotation_phone_2",
    "rotation_phone_3", "location_phone_1", "location_phone_2",
})


def _text_fields(model):
    from django.db import models as dj_models
    return [
        f.name
        for f in model._meta.concrete_fields
        if isinstance(f, (dj_models.CharField, dj_models.TextField))
        and not isinstance(f, (dj_models.SlugField, dj_models.URLField, dj_models.EmailField))
        and f.name not in _SKIP_FIELDS
    ]


def _set_phone_fields(apps, counts):
    SiteSettings = apps.get_model("core", "SiteSettings")
    required = ("phone_primary", "rotation_phone_1", "rotation_phone_2", "rotation_phone_3", "location_phone_1")
    optional = ("location_phone_2",)
    for row in SiteSettings.objects.all():
        changes = {}
        for field in required:
            if getattr(row, field) != _KEEP_DISPLAY:
                changes[field] = _KEEP_DISPLAY
        for field in optional:
            value = getattr(row, field) or ""
            if value.strip() and _national(value) != _KEEP:
                changes[field] = ""
        if row.whatsapp_number != _KEEP_WHATSAPP:
            changes["whatsapp_number"] = _KEEP_WHATSAPP
        if changes:
            SiteSettings.objects.filter(pk=row.pk).update(**changes)
            for field in changes:
                counts[f"core.SiteSettings.{field}"] += 1

    Branch = apps.get_model("branches", "Branch")
    for row in Branch.objects.exclude(phone=""):
        if _national(row.phone) != _KEEP:
            Branch.objects.filter(pk=row.pk).update(phone="")
            counts["branches.Branch.phone"] += 1


def _scrub_models(apps, counts):
    for app_label, model_name in _CONTENT_MODELS:
        try:
            model = apps.get_model(app_label, model_name)
        except LookupError:
            continue
        fields = _text_fields(model)
        if not fields:
            continue
        for row in model.objects.all().iterator():
            changes = {}
            for field in fields:
                value = getattr(row, field) or ""
                if not value or _RETIRED not in re.sub(r"\D", "", value):
                    continue
                new = _scrub_copy(value)
                if new != value:
                    changes[field] = new
            if changes:
                model.objects.filter(pk=row.pk).update(**changes)
                for field in changes:
                    counts[f"{app_label}.{model_name}.{field}"] += 1


def _forward(apps, schema_editor):
    counts = Counter()
    _set_phone_fields(apps, counts)
    _scrub_models(apps, counts)
    total = sum(counts.values())
    print(f"\n  [core.0015] phone fields updated: {total}")
    for key in sorted(counts):
        print(f"  [core.0015]   {key}: {counts[key]}")


def _noop(apps, schema_editor):
    """Reverse is a no-op — do not re-expose the retired Soukenická number."""


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0014_sitesettings_phone_defaults"),
        ("branches", "0002_update_black_diamond_contact"),
    ]

    operations = [
        migrations.RunPython(_forward, _noop),
    ]
