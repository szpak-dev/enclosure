import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("security", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="GuidanceReview",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "request",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="guidance_review",
                        to="security.approvalrequest",
                    ),
                ),
                ("preview", models.JSONField()),
                ("consumed", models.BooleanField(default=False)),
            ],
        ),
    ]
