from django.contrib import admin
from .models import Dataset


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):

    list_display = (
        "original_name",
        "file_type",
        "row_count",
        "column_count",
        "created_at",
    )

    search_fields = ("original_name",)

    list_filter = ("file_type", "created_at")