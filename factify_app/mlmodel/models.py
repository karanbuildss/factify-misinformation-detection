from django.db import models


class PredictionRecord(models.Model):
    LABEL_CHOICES = [
        ("accurate", "Accurate"),
        ("misinformation", "Misinformation"),
        ("unverified", "Unverified"),
    ]

    input_text = models.TextField()

    predicted_label = models.CharField(
        max_length=50,
        choices=LABEL_CHOICES,
    )
    confidence = models.FloatField(default=0.0)
    accurate_probability = models.FloatField(default=0.0)
    misinformation_probability = models.FloatField(default=0.0)

    detected_domain = models.CharField(max_length=100, blank=True)
    claim_text = models.TextField(blank=True)

    extracted_entities = models.JSONField(default=list, blank=True)
    lime_explanation = models.JSONField(default=list, blank=True)
    shap_explanation = models.JSONField(default=list, blank=True)

    bert_embedding = models.JSONField(default=list, blank=True)

    kg_nodes = models.JSONField(default=list, blank=True)
    kg_relationships = models.JSONField(default=list, blank=True)

    claim_evidence = models.JSONField(default=dict, blank=True)
    claim_evidence_score = models.FloatField(default=0.0)
    claim_evidence_label = models.CharField(
        max_length=50,
        choices=LABEL_CHOICES,
        blank=True,
    )
    external_evidence = models.JSONField(default=dict, blank=True)
    external_evidence_score = models.FloatField(default=0.5)
    external_evidence_stance = models.CharField(
        max_length=100,
        blank=True,
    )

    graph_embedding = models.JSONField(default=list, blank=True)
    graph_score = models.FloatField(null=True, blank=True)
    gat_probability = models.FloatField(null=True, blank=True)
    gat_label = models.CharField(
        max_length=50,
        choices=LABEL_CHOICES,
        blank=True,
    )

    hybrid_score = models.FloatField(null=True, blank=True)
    final_label = models.CharField(
        max_length=50,
        choices=LABEL_CHOICES,
        blank=True,
    )
    fusion_method = models.CharField(
        max_length=100,
        default="weighted_late_fusion",
    )
    attention_weights = models.JSONField(default=list, blank=True)

    model_name = models.CharField(
        max_length=100,
        default="bert-base-uncased",
    )
    xai_method = models.CharField(
        max_length=100,
        default="LIME",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.predicted_label} ({self.confidence:.4f}) - {self.input_text[:60]}"
