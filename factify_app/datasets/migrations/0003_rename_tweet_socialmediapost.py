# Generated manually to preserve existing Tweet rows while aligning with the ontology.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("datasets", "0002_tweet_claim_type_tweet_domain_and_more"),
    ]

    operations = [
        migrations.RenameModel(
            old_name="Tweet",
            new_name="SocialMediaPost",
        ),
        migrations.RenameField(
            model_name="socialmediapost",
            old_name="tweet_id",
            new_name="post_id",
        ),
        migrations.RenameField(
            model_name="socialmediapost",
            old_name="tweet_text",
            new_name="post_text",
        ),
        migrations.RenameField(
            model_name="socialmediapost",
            old_name="tweet_type",
            new_name="post_type",
        ),
        migrations.RenameField(
            model_name="socialmediapost",
            old_name="tweet_url",
            new_name="post_url",
        ),
        migrations.RenameField(
            model_name="socialmediapost",
            old_name="retweet_count",
            new_name="repost_count",
        ),
        migrations.AddField(
            model_name="socialmediapost",
            name="platform",
            field=models.CharField(default="X", max_length=50),
        ),
        migrations.AlterField(
            model_name="socialmediapost",
            name="dataset",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="posts",
                to="datasets.datasetsource",
            ),
        ),
    ]
