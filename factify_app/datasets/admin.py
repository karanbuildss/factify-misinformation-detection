from django.contrib import admin
from .models import DatasetSource, SocialMediaPost


@admin.register(DatasetSource)
class DatasetSourceAdmin(admin.ModelAdmin):
    list_display = ("name", "source_type", "uploaded_at")
    search_fields = ("name", "description")


@admin.register(SocialMediaPost)
class SocialMediaPostAdmin(admin.ModelAdmin):
    list_display = (
        "post_id",
        "platform",
        "author_username",
        "source_type",
        "source_query",
        "created_at",
    )
    search_fields = ("post_id", "author_username", "post_text")
    list_filter = ("platform", "source_type", "created_at")
