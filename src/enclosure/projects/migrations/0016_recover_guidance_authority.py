import django.db.models.deletion
from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.recorder import MigrationRecorder


class RecoverAuthority:
    def apply(self, apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
        database = schema_editor.connection.alias
        cutoff = (
            MigrationRecorder(schema_editor.connection)
            .migration_qs.get(app="projects", name="0015_guidance_authority")
            .applied
        )
        record = apps.get_model("records", "Record")
        unverified = apps.get_model("projects", "UnverifiedGuidance")
        authority = apps.get_model("projects", "GuidanceAuthority")
        projects = apps.get_model("projects", "Project").objects.using(database)
        reviews = apps.get_model("security", "GuidanceReview").objects.using(database)
        records = record.objects.using(database)
        known_new = (
            apps.get_model("records", "RecordVersion").objects.using(database).filter(revision=1, saved_at__gt=cutoff)
        )
        legacy = records.exclude(pk__in=known_new.values("record_id"))
        unverified.objects.using(database).bulk_create(
            [unverified(record_id=key) for key in legacy.values_list("pk", flat=True).iterator()],
            batch_size=1000,
        )
        pairs: set[tuple[str, str]] = set()
        for impact in reviews.values_list("preview__impact", flat=True).iterator():
            for scope in impact["scopes"]:
                pairs.add((scope["project_id"], scope["record_id"]))
            for relation in impact["relationships"]:
                pairs.add((relation["project_id"], relation["source_record_id"]))
                pairs.add((relation["project_id"], relation["target_record_id"]))
        owners = set(projects.filter(pk__in={owner for owner, _ in pairs}).values_list("pk", flat=True))
        sources = set(records.filter(pk__in={key for _, key in pairs}).values_list("pk", flat=True))
        authority.objects.using(database).bulk_create(
            [
                authority(project_id=owner, record_id=key)
                for owner, key in sorted(pairs)
                if owner in owners and key in sources
            ],
            ignore_conflicts=True,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("projects", "0015_guidance_authority"),
        ("records", "0002_record_history"),
        ("security", "0002_guidance_review"),
    ]

    operations = [
        migrations.CreateModel(
            name="UnverifiedGuidance",
            fields=[
                (
                    "record",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        primary_key=True,
                        serialize=False,
                        to="records.record",
                    ),
                ),
            ],
        ),
        migrations.RunPython(RecoverAuthority().apply, reverse_code=migrations.RunPython.noop),
    ]
