import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("records", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name="record",
            name="revision",
            field=models.PositiveBigIntegerField(default=1),
        ),
        migrations.CreateModel(
            name="RecordVersion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("revision", models.PositiveBigIntegerField()),
                ("title", models.CharField(max_length=255)),
                ("saved_at", models.DateTimeField(auto_now_add=True)),
                ("document", models.JSONField()),
                (
                    "record",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="versions", to="records.record"
                    ),
                ),
            ],
            options={
                "constraints": [models.UniqueConstraint(fields=("record", "revision"), name="record_version_unique")],
            },
        ),
        migrations.RunSQL(
            """
            INSERT INTO records_recordversion (record_id, revision, title, saved_at, document)
            SELECT r.id, r.revision, r.title, CURRENT_TIMESTAMP, jsonb_build_object(
                'category', jsonb_build_object('id', c.id, 'title', c.title, 'schema_version', c.schema_version),
                'schema_version', r.schema_version,
                'content', r.content,
                'tags', COALESCE((SELECT jsonb_agg(jsonb_build_object('id', t.id, 'name', t.name) ORDER BY t.id)
                         FROM records_record_tags rt JOIN records_tag t ON rt.tag_id = t.id
                         WHERE rt.record_id = r.id), '[]'::jsonb),
                'resources', COALESCE((
                    SELECT jsonb_agg(jsonb_build_object(
                        'path', a.path, 'language', a.language, 'content', a.content
                    ) ORDER BY a.path) FROM records_resource a WHERE a.record_id = r.id
                ), '[]'::jsonb)
            )
            FROM records_record r JOIN records_category c ON c.id = r.category_id
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
