from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("notifications", "0002_original_recipients"),
    ]

    operations = [
        migrations.AddField(
            model_name="storedevent",
            name="replacement_audiences",
            field=models.JSONField(default=list, editable=False),
        ),
        migrations.RunSQL(
            """
            UPDATE notifications_storedevent AS event
            SET replacement_audiences = jsonb_build_array(audience.recipients)
            FROM (
                SELECT event_id, jsonb_agg(recipient_id::text ORDER BY recipient_id::text) AS recipients
                FROM notifications_noticedelivery
                GROUP BY event_id
            ) AS audience
            WHERE event.id = audience.event_id AND NOT (event.original_recipients @> audience.recipients)
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
