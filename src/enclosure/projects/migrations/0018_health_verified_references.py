from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0017_publication_conformance_outline"),
    ]

    operations = [
        migrations.AddField(
            model_name="healthartifact",
            name="verified_references",
            field=models.TextField(db_default="", editable=False),
        ),
    ]
