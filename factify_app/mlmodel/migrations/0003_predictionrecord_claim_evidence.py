from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("mlmodel", "0002_predictionrecord_gat_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="predictionrecord",
            name="claim_evidence",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="predictionrecord",
            name="claim_evidence_score",
            field=models.FloatField(default=0.0),
        ),
        migrations.AddField(
            model_name="predictionrecord",
            name="claim_evidence_label",
            field=models.CharField(
                blank=True,
                choices=[
                    ("accurate", "Accurate"),
                    ("misinformation", "Misinformation"),
                    ("unverified", "Unverified"),
                ],
                max_length=50,
            ),
        ),
    ]
