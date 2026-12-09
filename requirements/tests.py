"""Client legal requirements: submission, reference numbers, documents and visibility."""

import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from appointments.factories import future_day, make_admin, make_client, make_lawyer, t
from appointments.services import request_appointment
from documents.models import Document
from notifications.models import Notification

from .models import LegalRequirement

MEDIA = tempfile.mkdtemp(prefix="wg-test-media-")

FORM = {
    "title": "Shop rent dispute",
    "category": "Property Law",
    "description": "Landlord refuses to return the security deposit.",
    "city": "Lahore",
    "meeting_type": "Lawyer Office",
    "preferred_date": "",
    "preferred_time": "",
    "budget": "To be discussed",
    "additional_requirements": "",
}


@override_settings(MEDIA_ROOT=MEDIA)
class RequirementTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.admin = make_admin()
        self.user, self.client_rec = make_client("Requirement Owner")
        self.other_user, _ = make_client("Someone Else")
        self.lawyer_user, self.lawyer = make_lawyer()

    def submit(self, **extra):
        self.client.force_login(self.user)
        return self.client.post(reverse("requirements:create"), {**FORM, **extra})

    def test_client_submits_requirement_with_document(self):
        pdf = SimpleUploadedFile("deposit.pdf", b"%PDF-1.4 sample", content_type="application/pdf")
        response = self.submit(documents=[pdf])
        requirement = LegalRequirement.objects.get()
        self.assertRedirects(response, requirement.get_absolute_url())
        self.assertRegex(requirement.reference, r"^WG-\d{4}-\d{5}$")
        self.assertEqual(requirement.status, LegalRequirement.Status.SUBMITTED)
        self.assertEqual(Document.objects.filter(requirement=requirement).count(), 1)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin, event="requirement_submitted"
            ).exists()
        )

    def test_reference_numbers_are_unique(self):
        self.submit()
        self.submit(title="Second matter")
        refs = list(LegalRequirement.objects.values_list("reference", flat=True))
        self.assertEqual(len(set(refs)), 2)

    def test_bad_file_type_rejected(self):
        exe = SimpleUploadedFile("run.exe", b"MZ", content_type="application/octet-stream")
        response = self.submit(documents=[exe])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(LegalRequirement.objects.exists())

    def test_past_preferred_date_rejected(self):
        response = self.submit(preferred_date="2020-01-01")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(LegalRequirement.objects.exists())

    def test_visibility(self):
        self.submit()
        requirement = LegalRequirement.objects.get()
        detail = reverse("requirements:detail", args=[requirement.pk])
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.client.force_login(self.lawyer_user)
        self.assertEqual(self.client.get(detail).status_code, 404)
        request_appointment(
            user=self.user,
            client=self.client_rec,
            advocate=self.lawyer,
            day=future_day(2),
            start=t(10),
            end=t(11),
            meeting_mode="Lawyer Office",
            requirement=requirement,
        )
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(detail).status_code, 200)

    def test_cancel_blocked_while_appointment_active(self):
        self.submit()
        requirement = LegalRequirement.objects.get()
        request_appointment(
            user=self.user,
            client=self.client_rec,
            advocate=self.lawyer,
            day=future_day(2),
            start=t(10),
            end=t(11),
            meeting_mode="Lawyer Office",
            requirement=requirement,
        )
        status_url = reverse("requirements:status", args=[requirement.pk])
        self.client.post(status_url, {"action": "cancel"})
        requirement.refresh_from_db()
        self.assertEqual(requirement.status, LegalRequirement.Status.APPOINTMENT_PENDING)

    def test_requirement_document_download_is_private(self):
        pdf = SimpleUploadedFile("a.pdf", b"%PDF-1.4 x", content_type="application/pdf")
        self.submit(documents=[pdf])
        doc = Document.objects.get()
        url = reverse("requirements:document", args=[doc.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.other_user)
        self.assertIn(self.client.get(url).status_code, (403, 404))
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
