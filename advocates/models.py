from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from clients.validators import phone_validator

PHOTO_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]
VERIFICATION_EXTENSIONS = ["pdf", "jpg", "jpeg", "png"]


def _check_size(file, megabytes):
    if file.size > megabytes * 1024 * 1024:
        raise ValidationError(f"The file is too large. The maximum size is {megabytes} MB.")


def validate_photo_size(file):
    _check_size(file, 2)


def validate_document_size(file):
    _check_size(file, 5)


class Advocate(models.Model):
    """A lawyer working in the chamber.

    Member 3's CaseFile and Member 5's Hearing link here with ForeignKeys.
    The dashboard shows `name`, so that field name must not change.
    """

    class Specialization(models.TextChoices):
        CRIMINAL = "Criminal Law"
        CIVIL = "Civil Law"
        FAMILY = "Family Law"
        CORPORATE = "Corporate Law"
        CONSTITUTIONAL = "Constitutional Law"
        PROPERTY = "Property Law"
        TAX = "Tax Law"
        BANKING = "Banking Law"
        LABOUR = "Labour Law"
        CONTRACT = "Contract Law"
        EMPLOYMENT = "Employment Law"
        OTHER = "Other"

    class Verification(models.TextChoices):
        PENDING = "Pending", "Pending Verification"
        VERIFIED = "Verified", "Verified"
        REJECTED = "Rejected", "Rejected"

    APPOINTMENT_MINUTES = [
        (30, "30 minutes"),
        (45, "45 minutes"),
        (60, "60 minutes"),
        (90, "90 minutes"),
    ]

    name = models.CharField("Advocate Name", max_length=150)
    phone = models.CharField("Phone Number", max_length=20, validators=[phone_validator])
    email = models.EmailField("Email Address", blank=True)
    bar_registration_number = models.CharField(
        "Bar Registration Number",
        max_length=50,
        blank=True,
        help_text="Optional. Must be unique if provided.",
    )
    specialization = models.CharField(
        "Specialization", max_length=50, choices=Specialization.choices, blank=True
    )
    address = models.TextField("Address", blank=True)

    # --- WakeelGarh lawyer profile (all optional for chamber-entered records) ---
    city = models.CharField("Practice City", max_length=80, blank=True)
    experience_years = models.PositiveSmallIntegerField(
        "Years of Experience", null=True, blank=True, validators=[MaxValueValidator(70)]
    )
    bio = models.TextField("Professional Introduction", max_length=1500, blank=True)
    photo = models.FileField(
        "Profile Photograph",
        upload_to="lawyer_photos/",
        blank=True,
        validators=[FileExtensionValidator(PHOTO_EXTENSIONS), validate_photo_size],
        help_text="Optional. JPG, PNG or WEBP, up to 2 MB.",
    )
    verification_document = models.FileField(
        "Verification Document",
        upload_to="lawyer_verification/",
        blank=True,
        validators=[FileExtensionValidator(VERIFICATION_EXTENSIONS), validate_document_size],
        help_text="Optional. Bar licence or ID card copy (PDF/JPG/PNG, up to 5 MB). "
        "Only the Super Admin can see it.",
    )
    verification_status = models.CharField(
        "Verification Status",
        max_length=20,
        choices=Verification.choices,
        default=Verification.PENDING,
        db_index=True,
    )
    verification_note = models.CharField("Verification Note", max_length=300, blank=True)
    verified_at = models.DateTimeField("Verified On", null=True, blank=True)
    accepting_appointments = models.BooleanField("Accepting New Appointments", default=True)
    appointment_minutes = models.PositiveSmallIntegerField(
        "Appointment Duration", choices=APPOINTMENT_MINUTES, default=60
    )
    created_at = models.DateTimeField("Registration Date", auto_now_add=True)
    updated_at = models.DateTimeField("Last Updated", auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]  # newest first
        constraints = [
            # Bar numbers are optional, so only non-empty values must be unique.
            models.UniqueConstraint(
                fields=["bar_registration_number"],
                condition=~Q(bar_registration_number=""),
                name="unique_bar_registration_number",
            )
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("advocates:detail", args=[self.pk])

    # --- WakeelGarh helpers -------------------------------------------------
    @property
    def is_verified(self):
        return self.verification_status == self.Verification.VERIFIED

    @property
    def login_user(self):
        """The linked login (User) or None."""
        profile = getattr(self, "user_profile", None)
        return profile.user if profile else None

    @property
    def is_bookable(self):
        """Shown in the public directory and open for booking."""
        user = self.login_user
        return bool(self.is_verified and self.accepting_appointments and user and user.is_active)

    @property
    def display_name(self):
        return self.name

    def profile_completion(self):
        """Percentage of the public profile that is filled in."""
        fields = [
            self.name,
            self.phone,
            self.email,
            self.bar_registration_number,
            self.specialization,
            self.city,
            self.address,
            self.bio,
            self.experience_years is not None,
            bool(self.photo),
        ]
        return round(100 * sum(1 for value in fields if value) / len(fields))

    @classmethod
    def public_queryset(cls):
        """Verified, active lawyers who accept bookings (the public directory)."""
        return cls.objects.filter(
            verification_status=cls.Verification.VERIFIED,
            user_profile__user__is_active=True,
        )
