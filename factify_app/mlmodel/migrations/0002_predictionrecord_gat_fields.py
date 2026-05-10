from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("mlmodel", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="predictionrecord",
            name="gat_probability",
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="predictionrecord",
            name="gat_label",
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
