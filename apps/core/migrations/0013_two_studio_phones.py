"""Two-studio phone update (owner's decision 2026-12-08).

Only +420 797 669 633 (Opletalova) and +420 778 622 334 (Soukenická) may
appear on the site. This migration:

1. sets the SiteSettings phone columns (one number per column),
2. sets Branch.phone by address (Opletalova / Soukenická, otherwise empty,
   so the page shows both numbers),
3. walks every text field of every content model and rewrites any other
   phone number with phone_scrub.rewrite_content (a link becomes one link per
   studio, a bare number becomes both numbers with street labels).  When the
   rewritten text no longer fits a CharField, the number is swapped in place
   for the first studio number instead (scrub_phones).

Customer data (contact requests, appointments, click logs) is left alone: a
customer's own number is not a studio number.

Idempotent: running twice produces the same result.
Forward-only (reverse is a no-op).
"""

from django.db import migrations, models

# Models whose rows are customer data or logs, not site content.
SKIP_MODELS = {
    'contact.contactrequest',
    'booking.appointment',
    'booking.bookingclick',
    'core.legacyredirect',
    'media_library.cloudinaryimage',
}
# Text fields that hold identifiers, paths or URLs, never copy.
SKIP_FIELD_PARTS = ('url', 'embed', 'slug', 'email', 'path', 'hash', '_id', 'icon')
PROJECT_APPS = (
    'core', 'branches', 'services', 'therapists', 'schedule', 'blog', 'faq',
    'booking', 'pages',
)


def _content_fields(Model):
    out = []
    for field in Model._meta.concrete_fields:
        if not isinstance(field, (models.CharField, models.TextField)):
            continue
        if isinstance(field, (models.SlugField, models.EmailField, models.URLField)):
            continue
        if field.choices or field.primary_key or field.unique:
            continue
        if any(part in field.name for part in SKIP_FIELD_PARTS):
            continue
        out.append(field)
    return out


def upgrade_phones(apps, schema_editor):
    # Frozen constants: this migration must not change behaviour when
    # phone_constants.py is updated. The two-studio era values are fixed here.
    from apps.core.phone_scrub import rewrite_content, foreign_phones, scrub_phones

    _FROZEN_STUDIOS = (("Opletalova", "797669633"), ("Soukenická", "778622334"))
    STUDIOS = _FROZEN_STUDIOS
    FIRST_NATIONAL = "797669633"

    allowed = {national for _label, national in STUDIOS}
    opl_label, opl_national = STUDIOS[0]
    sou_label, sou_national = STUDIOS[1]
    opl_display = f"+420 {opl_national[:3]} {opl_national[3:6]} {opl_national[6:]}"
    sou_display = f"+420 {sou_national[:3]} {sou_national[3:6]} {sou_national[6:]}"

    # 1. SiteSettings phone columns (hold exactly one number each).
    SiteSettings = apps.get_model('core', 'SiteSettings')
    rows = SiteSettings.objects.all().update(
        phone_primary=opl_display,
        whatsapp_number=f"420{opl_national}",
        rotation_phone_1=opl_display,
        rotation_phone_2=sou_display,
        rotation_phone_3=opl_display,
        location_phone_1=opl_display,
        location_phone_2=sou_display,
    )
    print(f'  two_studio_phones: SiteSettings rows = {rows}')

    # 2. Branch.phone by address.
    Branch = apps.get_model('branches', 'Branch')
    for branch in Branch.objects.all():
        addr = (branch.address or '').lower()
        if opl_label.lower() in addr:
            new_phone = opl_display
        elif sou_label.lower() in addr:
            new_phone = sou_display
        else:
            new_phone = ''
        if branch.phone != new_phone:
            branch.phone = new_phone
            branch.save(update_fields=['phone'])

    # 3. Every text field of every content model.
    for app_label in PROJECT_APPS:
        try:
            app_models = apps.get_app_config(app_label).get_models()
        except LookupError:
            continue
        for Model in app_models:
            if Model._meta.label_lower in SKIP_MODELS:
                continue
            fields = _content_fields(Model)
            if not fields:
                continue
            changed = 0
            for obj in Model.objects.all().iterator():
                dirty = []
                for field in fields:
                    val = getattr(obj, field.name) or ''
                    if not val or not foreign_phones(val, allowed):
                        continue
                    new_val = rewrite_content(val, studios=STUDIOS)
                    # An overlong value aborts the PostgreSQL transaction.
                    if field.max_length is not None and len(new_val) > field.max_length:
                        new_val = scrub_phones(val, allowed=allowed, fallback=FIRST_NATIONAL)
                    if new_val != val:
                        setattr(obj, field.name, new_val)
                        dirty.append(field.name)
                if dirty:
                    obj.save(update_fields=dirty)
                    changed += 1
            if changed:
                print(f'  two_studio_phones: {Model._meta.label} rows changed = {changed}')


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0012_phone_lockdown'),
        ('blog', '0003_rewrite_retired_service_links'),
        ('branches', '0002_update_black_diamond_contact'),
        ('faq', '0004_update_contact_address'),
        ('services', '0008_update_contact_address_in_content'),
        ('therapists', '0005_update_contact_address_in_content'),
        ('schedule', '0005_update_work_address_to_praha'),
        ('booking', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(upgrade_phones, migrations.RunPython.noop),
    ]
