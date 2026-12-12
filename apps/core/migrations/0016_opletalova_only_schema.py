# Update SiteSettings field defaults to reflect the single-studio decision
# (owner's decision 2026-12-12: only Opletalova +420 797 669 633).

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0015_opletalova_only_data"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sitesettings",
            name="rotation_phone_2",
            field=models.CharField(
                default="+420 797 669 633",
                max_length=30,
                verbose_name="Rotating phone 2",
            ),
        ),
        migrations.AlterField(
            model_name="sitesettings",
            name="location_phone_2",
            field=models.CharField(
                blank=True,
                default="",
                max_length=30,
                verbose_name="Phone (studio 2 — retired)",
            ),
        ),
    ]
