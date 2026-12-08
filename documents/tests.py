import shutil
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from activity.models import ActivityLog
from activity.testing import make_case, make_staff
from documents.models import Document

TEMP_MEDIA = tempfile.mkdtemp(prefix="lexchamber-test-media-")


def pdf(name="petition.pdf", size=None):
    content = b"%PDF-1.4 fictional test file" if size is None else b"0" * size
    return SimpleUploadedFile(name, content, content_type="application/pdf")


@override_settings(MEDIA_ROOT=TEMP_MEDIA, DOCUMENT_MAX_UPLOAD_MB=1)
class DocumentTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.staff = make_staff()
        self.client.force_login(self.staff)
        self.case = make_case()

    def upload(self, **overrides):
        data = {"case": self.case.pk, "title": "Plaint", "category": "Petition", "file": pdf()}
        data.update(overrides)
        return self.client.post(reverse("documents:create"), data)

    def test_upload_saves_file_logs_activity_and_redirects_to_case(self):
        response = self.upload()
        self.assertRedirects(response, self.case.get_absolute_url() + "#documents")
        document = Document.objects.get()
        self.assertEqual(document.uploaded_by, self.staff)
        self.assertTrue(Path(document.file.path).exists())
        self.assertTrue(document.file.name.startswith(f"case_documents/case_{self.case.pk}/"))
        self.assertTrue(
            ActivityLog.objects.filter(
                action=ActivityLog.Action.DOCUMENT_UPLOADED, case=self.case
            ).exists()
        )
        detail = self.client.get(self.case.get_absolute_url())
        self.assertContains(detail, "Plaint")

    def test_disallowed_extension_is_rejected(self):
        response = self.upload(file=SimpleUploadedFile("script.exe", b"MZ"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "File extension")
        self.assertFalse(Document.objects.exists())

    def test_file_too_large_is_rejected(self):
        response = self.upload(file=pdf(size=1024 * 1024 + 1))
        self.assertContains(response, "The file is too large")
        self.assertFalse(Document.objects.exists())

    def test_download_is_staff_only_attachment(self):
        self.upload()
        document = Document.objects.get()
        response = self.client.get(reverse("documents:download", args=[document.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), b"%PDF-1.4 fictional test file")
        self.client.logout()
        response = self.client.get(reverse("documents:download", args=[document.pk]))
        self.assertEqual(response.status_code, 302)  # sent to the login page

    def test_missing_file_gives_404(self):
        self.upload()
        document = Document.objects.get()
        Path(document.file.path).unlink()
        response = self.client.get(reverse("documents:download", args=[document.pk]))
        self.assertEqual(response.status_code, 404)

    def test_delete_confirms_then_removes_record_and_file(self):
        self.upload()
        document = Document.objects.get()
        path = Path(document.file.path)
        response = self.client.get(reverse("documents:delete", args=[document.pk]))
        self.assertContains(response, "permanently delete this document")
        response = self.client.post(reverse("documents:delete", args=[document.pk]))
        self.assertRedirects(response, self.case.get_absolute_url() + "#documents")
        self.assertFalse(Document.objects.exists())
        self.assertFalse(path.exists())

    def test_list_filters_by_category(self):
        self.upload()
        self.upload(title="Stay order", category="Court Order", file=pdf("order.pdf"))
        response = self.client.get(reverse("documents:list"), {"category": "Court Order"})
        self.assertContains(response, "Stay order")
        self.assertNotContains(response, ">Plaint<")

    def test_upload_prefills_case_from_query(self):
        response = self.client.get(reverse("documents:create"), {"case": self.case.pk})
        self.assertEqual(response.context["form"].initial["case"], self.case)
