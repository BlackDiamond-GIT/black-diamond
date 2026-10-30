"""Phone lockdown: hard-code all site phones to the three allowed numbers.

Owner's decision 2026-10-30. Only +420 607 365 598 / +420 797 669 633 /
+420 778 622 334 are allowed. MAIN (+420 607 365 598) replaces every non-allowed
number. WA target is always MAIN. Phone rotation is effectively disabled
(all slots point to MAIN) — the context processor bypasses DB values.

Forward-only (reverse is a no-op).
"""

from django.db import migrations

MAIN_DISPLAY = '+420 607 365 598'
MAIN_TEL = '+420607365598'
MAIN_WA = '420607365598'
MAIN_WA_URL_DIGITS = '420607365598'

# Patterns that must be replaced by MAIN equivalents in text/HTML fields.
# Order: longest patterns first to avoid partial matches.
TEXT_REPLACEMENTS = (
    # Display numbers (with spaces) — non-MAIN numbers
    ('+420 797 669 633', MAIN_DISPLAY),
    ('+420 778 622 334', MAIN_DISPLAY),
    # tel: href patterns
    ('tel:+420797669633', f'tel:{MAIN_TEL}'),
    ('tel:+420778622334', f'tel:{MAIN_TEL}'),
    # wa.me patterns — always MAIN for WA
    ('wa.me/420797669633', f'wa.me/{MAIN_WA_URL_DIGITS}'),
    ('wa.me/420778622334', f'wa.me/{MAIN_WA_URL_DIGITS}'),
    # Bare digit strings (e.g. in JSON-LD "telephone" values)
    ('"420797669633"', f'"{MAIN_WA_URL_DIGITS}"'),
    ('"420778622334"', f'"{MAIN_WA_URL_DIGITS}"'),
)

_TEXT_FIELDS_BY_MODEL = {
    # (app_label, model_name): [field_name, ...]
    ('core', 'sitesettings'): [],  # handled separately via field updates
    ('blog', 'article'): [
        'body_cs', 'body_en', 'body_ru',
        'meta_description_cs', 'meta_description_en', 'meta_description_ru',
    ],
    ('core', 'contentpage'): ['body_cs', 'body_en', 'body_ru'],
}


def lock_phones(apps, schema_editor):
    total = 0

    # 1. SiteSettings — set all phone fields to MAIN.
    SiteSettings = apps.get_model('core', 'SiteSettings')
    rows = SiteSettings.objects.all().update(
        phone_primary=MAIN_DISPLAY,
        whatsapp_number=MAIN_WA,
        rotation_phone_1=MAIN_DISPLAY,
        rotation_phone_2=MAIN_DISPLAY,
        rotation_phone_3=MAIN_DISPLAY,
        location_phone_1=MAIN_DISPLAY,
    )
    print(f'  phone_lockdown: SiteSettings rows updated = {rows}')
    total += rows

    # 2. Text fields in Article and ContentPage.
    for (app_label, model_name), fields in _TEXT_FIELDS_BY_MODEL.items():
        if not fields:
            continue
        Model = apps.get_model(app_label, model_name)
        changed = 0
        for obj in Model.objects.all().iterator():
            dirty = []
            for field in fields:
                val = getattr(obj, field, '') or ''
                updated = val
                for old, new in TEXT_REPLACEMENTS:
                    updated = updated.replace(old, new)
                if updated != val:
                    setattr(obj, field, updated)
                    dirty.append(field)
            if dirty:
                obj.save(update_fields=dirty)
                changed += 1
        print(f'  phone_lockdown: {app_label}.{model_name} rows with text replacements = {changed}')
        total += changed

    # 3. Branch records — set non-allowed phones to MAIN.
    try:
        Branch = apps.get_model('branches', 'branch')
        from django.db.models import Q
        branch_count = Branch.objects.exclude(
            phone__in=[MAIN_DISPLAY, '+420 797 669 633', '+420 778 622 334', '']
        ).update(phone=MAIN_DISPLAY)
        print(f'  phone_lockdown: branches.Branch rows updated = {branch_count}')
        total += branch_count
    except LookupError:
        pass

    print(f'  phone_lockdown: total operations = {total}')


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0011_update_company_contact_details'),
        ('blog', '0003_rewrite_retired_service_links'),
    ]

    operations = [
        migrations.RunPython(lock_phones, migrations.RunPython.noop),
    ]
