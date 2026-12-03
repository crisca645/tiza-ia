# Generada por Django 5.2.20 el 2026-12-03 a las 02:28

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('consultas', '0002_user_ownership'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='conversation',
            name='conv_session_key_no_vacia',
        ),
        migrations.RemoveField(
            model_name='conversation',
            name='session_key',
        ),
    ]
