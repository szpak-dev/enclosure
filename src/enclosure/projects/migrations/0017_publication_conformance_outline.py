from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0016_recover_guidance_authority"),
    ]

    operations = [
        migrations.AddField(
            model_name="architecturecontractpublication",
            name="conformance_outline",
            field=models.TextField(db_default="", editable=False),
        ),
    ]
