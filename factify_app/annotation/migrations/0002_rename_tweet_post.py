# Generated manually to preserve existing InformationLabel rows.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("datasets", "0003_rename_tweet_socialmediapost"),
        ("annotation", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="informationlabel",
            old_name="tweet",
            new_name="post",
        ),
        migrations.AlterField(
            model_name="informationlabel",
            name="post",
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="information_label",
                to="datasets.socialmediapost",
            ),
        ),
    ]
