from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0008_structural_architecture_publication"),
    ]

    operations = [
        migrations.CreateModel(
            name="ArchitectureEvidenceDocument",
            fields=[
                ("revision", models.CharField(max_length=64, primary_key=True, serialize=False)),
                ("inputs", models.TextField()),
                ("records", models.TextField()),
            ],
        ),
    ]
