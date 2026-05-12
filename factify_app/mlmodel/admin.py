from django.contrib import admin

from .models import PredictionRecord


@admin.register(PredictionRecord)
class PredictionRecordAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "predicted_label",
        "confidence",
        "detected_domain",
        "claim_evidence_label",
        "claim_evidence_score",
        "hybrid_score",
        "final_label",
        "created_at",
    )
    search_fields = (
        "input_text",
        "claim_text",
        "predicted_label",
        "detected_domain",
        "claim_evidence_label",
    )
    list_filter = (
        "predicted_label",
        "final_label",
        "detected_domain",
        "claim_evidence_label",
        "xai_method",
        "created_at",
    )
