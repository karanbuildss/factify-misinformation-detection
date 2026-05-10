from django.db import models
from datasets.models import SocialMediaPost


class InformationLabel(models.Model):
    LABEL_CHOICES = [
        ("misinformation", "Misinformation"),
        ("accurate", "Accurate"),
        ("unverified", "Unverified"),
        ("satire", "Satire"),
    ]

    ANNOTATOR_TYPE_CHOICES = [
        ("human", "Human Annotator"),
        ("model", "Automated Model"),
    ]

    post = models.OneToOneField(
        SocialMediaPost,
        on_delete=models.CASCADE,
        related_name="information_label"
    )

    label = models.CharField(max_length=50, choices=LABEL_CHOICES)
    confidence = models.FloatField(default=0.0)
    annotator_type = models.CharField(
        max_length=50,
        choices=ANNOTATOR_TYPE_CHOICES,
        default="human"
    )
    annotator_name = models.CharField(max_length=200, blank=True)
    annotation_method = models.CharField(max_length=200, blank=True)
    annotation_notes = models.TextField(blank=True)

    annotated_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.post.post_id} - {self.label}"
