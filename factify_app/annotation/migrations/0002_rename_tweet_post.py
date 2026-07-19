# Generated manually to preserve existing InformationLabel rows.
#
# This migration is intentionally kept as a no-op for fresh test databases.
# The project originally renamed Tweet to SocialMediaPost and then renamed the
# InformationLabel relation from tweet to post. For a fresh migration replay,
# annotation.0001 now creates the final post relation directly, while existing
# databases can still keep this migration recorded as applied.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("datasets", "0003_rename_tweet_socialmediapost"),
        ("annotation", "0001_initial"),
    ]

    operations = []
