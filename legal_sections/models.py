import re

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.urls import reverse

section_number_validator = RegexValidator(
    regex=r"^\s*[0-9]+[A-Za-z0-9\-() ]*$",  # checked before normalising
    message="Use a section number such as 302, 489-F, 561-A or 12(2).",
)


class LegalAct(models.Model):
    """A Pakistani statute, e.g. Pakistan Penal Code, 1860 (PPC)."""

    name = models.CharField("Act Name", max_length=200)
    short_name = models.CharField(
        "Short Name", max_length=30, help_text="Abbreviation, e.g. PPC or CrPC."
    )
    year = models.PositiveSmallIntegerField(
        "Year", validators=[MinValueValidator(1800), MaxValueValidator(2100)]
    )
    description = models.TextField("Description", blank=True)
    source_url = models.URLField("Official Source URL", max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "legal act"
        ordering = ["year", "name"]
        constraints = [
            # Case-insensitive: "ppc" and "PPC" count as the same act.
            models.UniqueConstraint(
                Lower("short_name"),
                name="unique_act_short_name",
                violation_error_message="An act with this short name already exists.",
            ),
            models.UniqueConstraint(
                Lower("name"),
                name="unique_act_name",
                violation_error_message="An act with this name already exists.",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.short_name})"

    def get_absolute_url(self):
        return reverse("legal_sections:act_detail", args=[self.pk])

    def clean(self):
        super().clean()
        self.name = " ".join((self.name or "").split())
        self.short_name = (self.short_name or "").strip()


class LegalSection(models.Model):
    """One section of a LegalAct, stored as reference information.

    Linking a section to a case is always a manual decision by chamber staff;
    nothing in LexChamber decides that a section applies to a case.
    """

    act = models.ForeignKey(
        LegalAct, on_delete=models.PROTECT, related_name="sections", verbose_name="Legal Act"
    )
    # Text, not a number, so values like "489-F" or "12(2)" are possible.
    section_number = models.CharField(
        "Section Number", max_length=20, validators=[section_number_validator]
    )
    heading = models.CharField("Heading", max_length=255)
    summary = models.TextField("Summary", help_text="Short plain-English explanation.")
    keywords = models.CharField(
        "Keywords", max_length=255, blank=True, help_text="Comma-separated search words."
    )
    is_active = models.BooleanField(
        "Active", default=True, help_text="Inactive sections are hidden from browsing."
    )
    source_url = models.URLField("Official Source URL", max_length=500, blank=True)
    is_verified = models.BooleanField(
        "Verified", default=False, help_text="Checked against the official source text."
    )
    verified_on = models.DateField("Verified On", null=True, blank=True)
    # Numeric part of section_number, so 34 sorts before 302. Set automatically.
    sort_order = models.PositiveIntegerField(default=0, editable=False)
    cases = models.ManyToManyField(
        "cases.CaseFile",
        through="CaseLegalSection",
        related_name="legal_sections",  # case.legal_sections.all()
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "legal section"
        ordering = ["act__year", "act__name", "sort_order", "section_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["act", "section_number"],
                name="unique_section_per_act",
                violation_error_message="This act already has a section with this number.",
            )
        ]

    def __str__(self):
        return f"{self.act.short_name} s.{self.section_number} — {self.heading}"

    def save(self, *args, **kwargs):
        self.section_number = self.normalize_section_number(self.section_number)
        match = re.match(r"\d+", self.section_number)
        self.sort_order = int(match.group()) if match else 0
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("legal_sections:section_detail", args=[self.pk])

    @staticmethod
    def normalize_section_number(value):
        return "".join((value or "").split()).upper()  # " 489-f " -> "489-F"

    def clean(self):
        super().clean()
        self.section_number = self.normalize_section_number(self.section_number)
        if self.is_verified and not (self.source_url and self.verified_on):
            raise ValidationError(
                "A verified section needs an official source URL and a verification date."
            )

    @property
    def keyword_list(self):
        return [word.strip() for word in self.keywords.split(",") if word.strip()]

    @property
    def reference_status(self):
        if self.is_verified:
            return f"Verified against official source on {self.verified_on:%d %b %Y}"
        return "Not yet verified against an official source"


class CaseLegalSection(models.Model):
    """A link, chosen by a staff member, between a case and a legal section."""

    case = models.ForeignKey(
        "cases.CaseFile", on_delete=models.CASCADE, related_name="section_links"
    )
    legal_section = models.ForeignKey(
        LegalSection, on_delete=models.PROTECT, related_name="case_links"
    )
    notes = models.CharField(
        "Notes",
        max_length=255,
        blank=True,
        help_text="Optional: why this section was linked to the case.",
    )
    created_at = models.DateTimeField("Linked On", auto_now_add=True)

    class Meta:
        verbose_name = "case legal section"
        ordering = ["legal_section__act__year", "legal_section__sort_order"]
        constraints = [
            models.UniqueConstraint(
                fields=["case", "legal_section"],
                name="unique_case_section_link",
                violation_error_message="This section is already linked to this case.",
            )
        ]

    def __str__(self):
        return f"{self.case.case_number} ↔ {self.legal_section}"
