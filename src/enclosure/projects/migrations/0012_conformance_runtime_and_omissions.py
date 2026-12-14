from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0011_clear_obsolete_health_artifacts")]

    operations = [
        migrations.RunSQL(
            sql=(
                "LOCK TABLE projects_healthartifactbudget IN EXCLUSIVE MODE; "
                "DELETE FROM projects_healthartifactentry; "
                "DELETE FROM projects_healthartifact;"
            ),
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.AlterField(
            model_name="healthartifactentry",
            name="collection",
            field=models.CharField(
                choices=[
                    ("findings", "FINDINGS"),
                    ("receipts", "RECEIPTS"),
                    ("evidence", "EVIDENCE"),
                    ("failures", "FAILURES"),
                    ("advisories", "ADVISORIES"),
                    ("omissions", "OMISSIONS"),
                ],
                max_length=16,
            ),
        ),
    ]
