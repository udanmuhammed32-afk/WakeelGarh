from django.test import TestCase
from django.urls import reverse

from activity.testing import make_case, make_staff
from notes.models import CaseNote


class CaseNoteTests(TestCase):
    def setUp(self):
        self.author = make_staff("author")
        self.other = make_staff("colleague")
        self.case = make_case()
        self.client.force_login(self.author)

    def test_add_note_shows_on_case_with_author_and_label(self):
        response = self.client.post(
            reverse("notes:create", args=[self.case.pk]), {"body": "Client called about dates."}
        )
        self.assertRedirects(response, self.case.get_absolute_url() + "#case-notes")
        note = CaseNote.objects.get()
        self.assertEqual(note.author, self.author)
        page = self.client.get(self.case.get_absolute_url())
        self.assertContains(page, "Internal Notes")
        self.assertContains(page, "Internal · Staff only")
        self.assertContains(page, "Client called about dates.")
        self.assertContains(page, "author")

    def test_blank_note_is_rejected(self):
        self.client.post(reverse("notes:create", args=[self.case.pk]), {"body": "   "})
        self.assertFalse(CaseNote.objects.exists())

    def test_add_requires_post(self):
        response = self.client.get(reverse("notes:create", args=[self.case.pk]))
        self.assertEqual(response.status_code, 405)

    def test_author_can_edit_and_delete_own_note(self):
        note = CaseNote.objects.create(case=self.case, author=self.author, body="Draft")
        response = self.client.post(reverse("notes:update", args=[note.pk]), {"body": "Final"})
        self.assertRedirects(response, note.get_absolute_url())
        note.refresh_from_db()
        self.assertEqual(note.body, "Final")
        self.assertEqual(self.client.get(reverse("notes:delete", args=[note.pk])).status_code, 405)
        self.client.post(reverse("notes:delete", args=[note.pk]))
        self.assertFalse(CaseNote.objects.exists())

    def test_other_staff_cannot_edit_or_delete(self):
        note = CaseNote.objects.create(case=self.case, author=self.author, body="Private")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("notes:update", args=[note.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("notes:delete", args=[note.pk])).status_code, 403)
        self.assertTrue(CaseNote.objects.exists())
        page = self.client.get(self.case.get_absolute_url())
        self.assertContains(page, "Private")  # can read
        self.assertNotContains(page, reverse("notes:update", args=[note.pk]))  # cannot edit

    def test_anonymous_cannot_add(self):
        self.client.logout()
        response = self.client.post(reverse("notes:create", args=[self.case.pk]), {"body": "x"})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(CaseNote.objects.exists())
