from django.contrib import admin
from .models import InformationLabel


@admin.register(InformationLabel)
class InformationLabelAdmin(admin.ModelAdmin):
    list_display = (
        "post",
        "label",
        "confidence",
        "annotator_type",
        "annotator_name",
        "annotated_at",
    )
    search_fields = ("post__post_id", "post__post_text", "annotator_name")
    list_filter = ("label", "annotator_type", "annotated_at")
