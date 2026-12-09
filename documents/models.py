import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse

ALLOWED_EXTENSIONS = [
    "pdf",
    "doc",
    "docx",
    "odt",
    "rtf",
    "txt",
    "jpg",
    "jpeg",
    "png",
    "xls",
    "xlsx",
]


def max_upload_bytes():
    return getattr(settings, "DOCUMENT_MAX_UPLOAD_MB", 10) * 1024 * 1024


def validate_file_size(file):
    limit = max_upload_bytes()
    if file.size > limit:
        raise ValidationError(
            f"The file is too large ({file.size / 1024 / 1024:.1f} MB). "
            f"The maximum size is {limit // (1024 * 1024)} MB."
        )


def document_upload_path(instance, filename):
    """Store each case's files in its own folder: media/case_documents/case_<id>/...

    Files attached to a client's legal requirement go to requirement_documents/.
    """
    if instance.case_id:
        return f"case_documents/case_{instance.case_id}/{filename}"
    return f"requirement_documents/req_{instance.requirement_id}/{filename}"


class Document(models.Model):
    """A file (petition, order, evidence, ...) attached to a case.

    Files are private: they are stored under MEDIA_ROOT and only served
    through the staff-only documents:download view.
    """

    class Category(models.TextChoices):
        PETITION = "Petition"
        COURT_ORDER = "Court Order"
        NOTICE = "Notice"
        EVIDENCE = "Evidence"
        AGREEMENT = "Agreement"
        OTHER = "Other"

    case = models.ForeignKey(
        "cases.CaseFile",
        on_delete=models.PROTECT,  # never lose documents by deleting a case
        related_name="documents",
        verbose_name="Case",
        null=True,
        blank=True,
    )
    # WakeelGarh: clients attach supporting files to a legal requirement.
    requirement = models.ForeignKey(
        "requirements.LegalRequirement",
        on_delete=models.PROTECT,
        related_name="documents",
        verbose_name="Legal Requirement",
        null=True,
        blank=True,
    )
    title = models.CharField("Document Title", max_length=200)
    category = models.CharField("Category", max_length=20, choices=Category.choices)
    file = models.FileField(
        "File",
        upload_to=document_upload_path,
        max_length=255,
        validators=[FileExtensionValidator(ALLOWED_EXTENSIONS), validate_file_size],
        help_text="PDF, Word, Excel, text or image files.",
    )
    remarks = models.CharField("Remarks", max_length=255, blank=True)
    shared_with_client = models.BooleanField(
        "Share with client",
        default=False,
        help_text="Tick only if the client may see and download this document in their portal.",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_documents",
    )
    uploaded_at = models.DateTimeField("Upload Date", auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(case__isnull=False) | models.Q(requirement__isnull=False),
                name="document_has_case_or_requirement",
            )
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("documents:detail", args=[self.pk])

    @property
    def filename(self):
        return os.path.basename(self.file.name)

    @property
    def extension(self):
        return os.path.splitext(self.file.name)[1].lstrip(".").upper()

    @property
    def size_display(self):
        try:
            size = self.file.size
        except (FileNotFoundError, OSError, ValueError):
            return "File missing"
        if size < 1024 * 1024:
            return f"{max(size / 1024, 0.1):.1f} KB"
        return f"{size / 1024 / 1024:.1f} MB"

    @property
    def icon(self):
        ext = self.extension.lower()
        if ext == "pdf":
            return "bi-file-earmark-pdf"
        if ext in {"doc", "docx", "odt", "rtf"}:
            return "bi-file-earmark-word"
        if ext in {"xls", "xlsx"}:
            return "bi-file-earmark-excel"
        if ext in {"jpg", "jpeg", "png"}:
            return "bi-file-earmark-image"
        return "bi-file-earmark-text"

    @property
    def visibility_label(self):
        return "Shared with client" if self.shared_with_client else "Internal"
