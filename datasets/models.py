
import os
import uuid

from django.db import models


def dataset_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"uploads/{uuid.uuid4().hex}{ext}"


class Dataset(models.Model):

    file = models.FileField(
        upload_to=dataset_upload_path
    )

    original_name = models.CharField(
        max_length=255
    )

    file_type = models.CharField(
        max_length=10
    )

    row_count = models.PositiveIntegerField(default=0)

    column_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name
