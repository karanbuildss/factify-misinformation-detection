from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("mlmodel", "0004_predictionrecord_shap_explanation"),
    ]

    operations = [
        migrations.AddField(
            model_name="predictionrecord",
            name="external_evidence",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="predictionrecord",
            name="external_evidence_score",
            field=models.FloatField(default=0.5),
        ),
        migrations.AddField(
            model_name="predictionrecord",
            name="external_evidence_stance",
            field=models.CharField(blank=True, max_length=100),
        ),
    ]
