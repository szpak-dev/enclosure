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
        migrations.RenameField(
            model_name="architecturecontractpublication",
            old_name="structural_units",
            new_name="structural_content",
        ),
        migrations.AddConstraint(
            model_name="architecturecontractpublication",
            constraint=models.CheckConstraint(
                condition=models.Q(schema_version__lt=ArchitecturePublicationVersion.UNIVERSAL_V2)
                | models.Q(structural_content__isnull=False, structural_content__has_keys=["inventory", "units"]),
                name="projects_arch_publication_inventory_required",
            ),
        ),
    ]
