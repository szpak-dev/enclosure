from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("notifications", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="storedevent",
            name="original_recipients",
            field=models.JSONField(default=list, editable=False),
        ),
        migrations.RunSQL(
            """
            UPDATE notifications_storedevent AS event
            SET original_recipients = audience.recipients
            FROM (
                SELECT event_id, jsonb_agg(recipient_id::text ORDER BY recipient_id) AS recipients
                FROM notifications_noticedelivery
                GROUP BY event_id
            ) AS audience
            WHERE event.id = audience.event_id
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
