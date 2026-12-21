from django.db import migrations, models

from ...shared.contracts.architecture import ArchitecturePublicationVersion


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0013_active_workspace"),
    ]

    operations = [
        migrations.RunSQL(
            sql=(
                "LOCK TABLE projects_healthartifactbudget IN EXCLUSIVE MODE; "
                "DELETE FROM projects_healthartifactentry; "
                "DELETE FROM projects_healthartifact;"
            ),
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.AddField(
            model_name="architecturecontractpublication",
            name="inventory",
            field=models.JSONField(null=True),
        ),
        migrations.AddConstraint(
            model_name="architecturecontractpublication",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("schema_version__lt", ArchitecturePublicationVersion.UNIVERSAL_V2),
                    models.Q(("inventory__isnull", False), ("structural_units__isnull", False)),
                    _connector="OR",
                ),
                name="projects_arch_publication_inventory_required",
            ),
        ),
    ]
