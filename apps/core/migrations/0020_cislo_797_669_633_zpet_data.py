"""Opletalova number back to +420 797 669 633 (Martin's decision 2026-12-14).

The switch to +420 776 599 705 earlier that day was stopped: the site keeps
the original Opletalova number. The previous migration already ran on the
live database, so this forward migration writes the original number back.

The new number in any notation (``+420 776 599 705``, ``+420776599705``,
``420776599705``, ``776-599-705``, ``&nbsp;`` spacing, ``tel:``/``wa.me/``/
``phone=`` links) becomes the original one in the same notation, in exactly
the fields the previous migration rewrote. Only the nine national digits
change. Customer data, logs and media records are left alone, as before.

Idempotent; forward-only (backwards is a no-op).
"""

from __future__ import annotations

import re
from collections import Counter

from django.db import migrations, models

_SEP = r"(?:[   .\-]|&nbsp;|&#160;)"
_OLD_RE = re.compile(
    rf"(?:(?<=420)|(?<!\d))776(?P<s1>{_SEP}?)599(?P<s2>{_SEP}?)705(?!\d)"
)

_PROJECT_APPS = (
    "core", "branches", "services", "therapists", "schedule", "blog", "faq", "booking",
)
# Customer data and logs: a customer's own number is not a studio number.
_SKIP_MODELS = frozenset({
    "contact.contactrequest",
    "booking.appointment",
    "booking.bookingclick",
    "media_library.cloudinaryimage",
})
# Text columns that hold identifiers, paths or URLs, never copy.
_SKIP_FIELD_PARTS = ("url", "embed", "slug", "email", "path", "hash", "_id", "icon")


def _swap(text):
    return _OLD_RE.sub(lambda m: f"797{m['s1']}669{m['s2']}633", text)


def _text_fields(model):
    out = []
    for f in model._meta.concrete_fields:
        if not isinstance(f, (models.CharField, models.TextField)):
            continue
        if isinstance(f, (models.SlugField, models.URLField, models.EmailField)):
            continue
        if f.primary_key or any(part in f.name for part in _SKIP_FIELD_PARTS):
            continue
        out.append(f.name)
    return out


def _swap_fields(model, fields, label, counts):
    for row in model.objects.all().iterator():
        changes = {}
        for field in fields:
            value = getattr(row, field) or ""
            if not value:
                continue
            new = _swap(value)
            if new != value:
                changes[field] = new
        if changes:
            model.objects.filter(pk=row.pk).update(**changes)
            for field in changes:
                counts[f"{label}.{field}"] += 1


def _forward(apps, schema_editor):
    counts = Counter()
    for app_label in _PROJECT_APPS:
        try:
            app_config = apps.get_app_config(app_label)
        except LookupError:
            continue
        for model in app_config.get_models():
            label = model._meta.label_lower
            if label in _SKIP_MODELS:
                continue
            fields = _text_fields(model)
            if fields:
                _swap_fields(model, fields, label, counts)

    LegacyRedirect = apps.get_model("core", "LegacyRedirect")
    _swap_fields(LegacyRedirect, ("new_path",), "core.legacyredirect", counts)

    total = sum(counts.values())
    print(f"\n  [core.0020] original Opletalova number written back in {total} field(s)")
    for key in sorted(counts):
        print(f"  [core.0020]   {key}: {counts[key]}")


def _noop(apps, schema_editor):
    """Reverse is a no-op — do not re-expose the retired number."""


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0019_cislo_797_669_633_zpet"),
        ("branches", "0002_update_black_diamond_contact"),
        ("services", "0008_update_contact_address_in_content"),
        ("therapists", "0005_update_contact_address_in_content"),
        ("schedule", "0005_update_work_address_to_praha"),
        ("blog", "0003_rewrite_retired_service_links"),
        ("faq", "0004_update_contact_address"),
        ("booking", "0001_initial"),
        ("contact", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(_forward, _noop),
    ]
