from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("projects", "0012_conformance_runtime_and_omissions")]

    operations = [
        migrations.AddField(
            model_name="workspacebinding",
            name="active",
            field=models.BooleanField(default=False),
        ),
        migrations.RunSQL(
            sql="""
                UPDATE projects_workspacebinding AS binding
                SET active = TRUE
                FROM (
                    SELECT DISTINCT ON (project_id) project_id, workspace_id
                    FROM projects_healthartifact
                    ORDER BY project_id, published_at DESC, id DESC
                ) AS latest
                WHERE binding.project_id = latest.project_id AND binding.id = latest.workspace_id
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.AddConstraint(
            model_name="workspacebinding",
            constraint=models.UniqueConstraint(
                fields=("project",), condition=models.Q(active=True), name="projects_one_active_workspace"
            ),
        ),
    ]
