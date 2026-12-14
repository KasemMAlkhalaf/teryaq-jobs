from django.db import migrations


def load(apps, schema_editor):
    from apps.catalog.models import load_catalog

    load_catalog(
        Governorate=apps.get_model('catalog', 'Governorate'),
        City=apps.get_model('catalog', 'City'),
        Category=apps.get_model('catalog', 'Category'),
        Skill=apps.get_model('catalog', 'Skill'),
    )


class Migration(migrations.Migration):
    dependencies = [('catalog', '0001_initial')]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
