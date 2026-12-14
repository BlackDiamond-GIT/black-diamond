"""New Opletalova number — stored data (owner's decision 2026-12-14).

The old Opletalova number +420 797 669 633 was misused and must not stay on
the site in any notation. The site's only number is now

  +420 776 599 705 (Opletalova, phone and WhatsApp)

What this migration does
------------------------
1. Every text column of the project's content models (SiteSettings phone
   columns, Branch.phone, pages, services, therapists, schedule, blog, FAQ,
   WhatsApp templates): the old number in any notation (``+420 797 669 633``,
   ``+420797669633``, ``420797669633``, ``797-669-633``, ``&nbsp;`` spacing,
   ``tel:``/``wa.me/``/``phone=`` links) becomes the new one in the same
   notation. Only the nine national digits change.
2. ``LegacyRedirect.new_path`` (a path column, skipped by step 1) gets the
   same swap explicitly.

Not touched: customer data and logs (contact requests, appointments, booking
clicks), media records, identifier/URL/path/slug/e-mail/hash/icon columns.
Other numbers are left as they are.

The numbers are frozen here: a migration must keep doing what it did when it
ran, whatever phone_constants.py turns into later.

Idempotent: a second run changes nothing.
Reverse: no-op. Rolling back would re-expose a retired number.
"""

from __future__ import annotations

import re
from collections import Counter

from django.db import migrations, models

_SEP = r"(?:[   .\-]|&nbsp;|&#160;)"
_OLD_RE = re.compile(
    rf"(?:(?<=420)|(?<!\d))797(?P<s1>{_SEP}?)669(?P<s2>{_SEP}?)633(?!\d)"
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
    return _OLD_RE.sub(lambda m: f"776{m['s1']}599{m['s2']}705", text)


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
    print(f"\n  [core.0018] old Opletalova number replaced in {total} field(s)")
    for key in sorted(counts):
        print(f"  [core.0018]   {key}: {counts[key]}")


def _noop(apps, schema_editor):
    """Reverse is a no-op — do not re-expose the retired number."""


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0017_cislo_776_599_705"),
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
