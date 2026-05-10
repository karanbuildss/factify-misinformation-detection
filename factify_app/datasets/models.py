from django.db import models


class DatasetSource(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    source_type = models.CharField(max_length=100, default="existing_dataset")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class SocialMediaPost(models.Model):
    dataset = models.ForeignKey(
        DatasetSource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts"
    )

    post_id = models.CharField(max_length=100, unique=True)
    platform = models.CharField(max_length=50, default="X")
    author_username = models.CharField(max_length=150, blank=True)
    author_display_name = models.CharField(max_length=200, blank=True)
    post_text = models.TextField()

    post_type = models.CharField(max_length=100, blank=True)
    domain = models.CharField(max_length=50, blank=True)
    claim_type = models.CharField(max_length=100, blank=True)
    is_misinformation = models.BooleanField(default=False)
    sensitive_content = models.BooleanField(default=False)

    post_url = models.URLField(blank=True)

    like_count = models.IntegerField(default=0)
    reply_count = models.IntegerField(default=0)
    repost_count = models.IntegerField(default=0)

    timestamp = models.DateTimeField(null=True, blank=True)
    scraped_at = models.DateTimeField(null=True, blank=True)

    source_type = models.CharField(max_length=100, blank=True)
    source_query = models.CharField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.author_username}: {self.post_text[:60]}"
