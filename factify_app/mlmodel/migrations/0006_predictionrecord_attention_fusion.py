from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("mlmodel", "0005_predictionrecord_external_evidence"),
    ]

    operations = [
        migrations.AddField(
            model_name="predictionrecord",
            name="attention_weights",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="predictionrecord",
            name="fusion_method",
            field=models.CharField(default="weighted_late_fusion", max_length=100),
        ),
    ]
