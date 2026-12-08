# Alter SiteSettings phone field defaults to use the two studio numbers.
# Hours fields are intentionally NOT altered here — they were pre-existing model
# drift unrelated to the two-studio phone task.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0013_two_studio_phones'),
    ]

    operations = [
        migrations.AlterField(
            model_name='sitesettings',
            name='location_phone_1',
            field=models.CharField(default='+420 797 669 633', max_length=30, verbose_name='Phone (studio 1 Opletalova)'),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='location_phone_2',
            field=models.CharField(blank=True, default='+420 778 622 334', max_length=30, verbose_name='Phone (studio 2 Soukenická)'),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='phone_primary',
            field=models.CharField(default='+420 797 669 633', max_length=30, verbose_name='Primary phone'),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='rotation_phone_1',
            field=models.CharField(default='+420 797 669 633', max_length=30, verbose_name='Rotating phone 1'),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='rotation_phone_2',
            field=models.CharField(default='+420 778 622 334', max_length=30, verbose_name='Rotating phone 2'),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='rotation_phone_3',
            field=models.CharField(default='+420 797 669 633', max_length=30, verbose_name='Rotating phone 3'),
        ),
        migrations.AlterField(
            model_name='sitesettings',
            name='whatsapp_number',
            field=models.CharField(default='420797669633', help_text='Not used by website — constants in phone_constants.py govern all WA links.', max_length=20, verbose_name='WhatsApp number (no +, no spaces)'),
        ),
    ]
