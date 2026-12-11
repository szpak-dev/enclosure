from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0007_architecturecontractpublication_and_more")]

    operations = [
        migrations.AddField(
            model_name="architecturecontractpublication",
            name="schema_version",
            field=models.PositiveIntegerField(default=1),
        ),
        migrations.AddField(
            model_name="architecturecontractpublication", name="structural_units", field=models.JSONField(null=True)
        ),
    ]
