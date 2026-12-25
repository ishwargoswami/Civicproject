"""Citizens used to be marked verified on every save, so making one of them an
official or a contractor approved them at once. Only staff verify people now."""
from django.db import migrations


def unverify_citizens(apps, schema_editor):
    apps.get_model('accounts', 'User').objects.filter(
        role='citizen', is_verified=True
    ).update(is_verified=False)


class Migration(migrations.Migration):
    dependencies = [('accounts', '0008_service_areas_and_organizations')]
    operations = [migrations.RunPython(unverify_citizens, migrations.RunPython.noop)]
