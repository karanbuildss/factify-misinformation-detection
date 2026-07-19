from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("mlmodel", "0003_predictionrecord_claim_evidence"),
    ]

    operations = [
        migrations.AddField(
            model_name="predictionrecord",
            name="shap_explanation",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
