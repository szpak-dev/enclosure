from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("projects", "0010_stored_health_artifacts")]

    operations = [
        migrations.RunSQL(
            sql=[
                "DELETE FROM projects_healthartifactentry",
                "DELETE FROM projects_healthartifact",
            ],
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
