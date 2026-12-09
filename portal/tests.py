"""Advocate and client portals: server-side authorization and data scoping."""

import shutil
import tempfile

from django.test import TestCase, override_settings
from django.urls import reverse

from activity.testing import PASSWORD
from documents.models import Document
from notes.models import CaseNote
from portal.models import ClientUpdate
from portal.testing import RoleFixtures, make_document, make_hearing
from tasks.models import Task

TEMP_MEDIA = tempfile.mkdtemp(prefix="lexchamber-portal-media-")
LOGIN = reverse("accounts:login")


def staff_urls(case, document=None):
    """A sample of admin-only pages (GET)."""
    urls = [
        reverse("dashboard:home"),
        reverse("clients:list"),
        reverse("advocates:list"),
        reverse("cases:list"),
        reverse("cases:detail", args=[case.pk]),
        reverse("cases:update", args=[case.pk]),
        reverse("hearings:list"),
        reverse("hearings:calendar"),
        reverse("legal_sections:list"),
        reverse("tasks:list"),
        reverse("documents:list"),
        reverse("courts:list"),
        reverse("activity:list"),
        reverse("dashboard:search") + "?q=CV",
        reverse("dashboard:reports"),
        reverse("accounts:users"),
    ]
    if document:
        urls += [
            reverse("documents:detail", args=[document.pk]),
            reverse("documents:download", args=[document.pk]),
        ]
    return urls


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PortalTestCase(RoleFixtures, TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.doc_a_internal = make_document(self.case_a, "Internal Draft A")
        self.doc_a_shared = make_document(self.case_a, "Shared Order A", shared=True)
        self.doc_b_shared = make_document(self.case_b, "Shared Order B", shared=True)
        self.hearing_a_next = make_hearing(self.case_a, 3, remarks="INTERNAL-REMARK")
        self.hearing_a_past = make_hearing(self.case_a, -10)
        self.hearing_b_next = make_hearing(self.case_b, 4)
        self.note_a = CaseNote.objects.create(case=self.case_a, body="CONFIDENTIAL-NOTE")
        self.update_a = ClientUpdate.objects.create(
            case=self.case_a, title="Hearing confirmed", message="Please arrive early."
        )
        self.update_b = ClientUpdate.objects.create(
            case=self.case_b, title="Other client update", message="Not for X."
        )


class UnauthenticatedTests(PortalTestCase):
    def test_portal_and_staff_pages_require_login(self):
        urls = [
            reverse("portal:advocate_dashboard"),
            reverse("portal:advocate_cases"),
            reverse("portal:advocate_case", args=[self.case_a.pk]),
            reverse("portal:advocate_document", args=[self.doc_a_internal.pk]),
            reverse("portal:client_dashboard"),
            reverse("portal:client_case", args=[self.case_a.pk]),
            reverse("portal:client_document", args=[self.doc_a_shared.pk]),
            reverse("accounts:home"),
        ] + staff_urls(self.case_a, self.doc_a_shared)
        urls.remove(reverse("dashboard:home"))  # "/" is the public landing page
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response["Location"].startswith(LOGIN))


class AdminRoleTests(PortalTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.admin)

    def test_admin_can_open_management_pages(self):
        for url in staff_urls(self.case_a, self.doc_a_shared):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_admin_dashboard_is_unchanged_and_has_user_accounts_link(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, "Welcome to WakeelGarh")
        self.assertContains(response, 'class="card lex-card lex-stat-card', count=4)
        self.assertContains(response, reverse("accounts:users"))

    def test_admin_does_not_use_the_portals(self):
        for url in (reverse("portal:advocate_dashboard"), reverse("portal:client_dashboard")):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_admin_shares_update_and_document_with_client(self):
        page = self.client.get(self.case_a.get_absolute_url())
        self.assertContains(page, "Updates for Client")
        url = reverse("portal:update_create", args=[self.case_a.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url, {"title": "Documents received", "message": "Thank you."})
        self.assertTrue(ClientUpdate.objects.filter(title="Documents received").exists())

        self.client.post(reverse("documents:share", args=[self.doc_a_internal.pk]))
        self.doc_a_internal.refresh_from_db()
        self.assertTrue(self.doc_a_internal.shared_with_client)

    def test_admin_removes_shared_update(self):
        self.client.post(reverse("portal:update_delete", args=[self.update_a.pk]))
        self.assertFalse(ClientUpdate.objects.filter(pk=self.update_a.pk).exists())

    def test_upload_form_offers_share_checkbox_defaulting_to_internal(self):
        self.assertContains(self.client.get(reverse("documents:create")), "Share with client")
        self.assertFalse(Document._meta.get_field("shared_with_client").default)


class AdvocateRoleTests(PortalTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.advocate_user)
        self.task_a = Task.objects.create(
            title="Prepare brief A", due_date=self.hearing_a_next.hearing_date, case=self.case_a
        )
        self.task_b = Task.objects.create(
            title="Prepare brief B", due_date=self.hearing_b_next.hearing_date, case=self.case_b
        )

    def test_dashboard_shows_only_assigned_work(self):
        response = self.client.get(reverse("portal:advocate_dashboard"))
        self.assertContains(response, "Advocate Dashboard")
        self.assertContains(response, "CV-A/2026")
        self.assertNotContains(response, "CV-B/2026")
        self.assertContains(response, "Prepare brief A")
        self.assertNotContains(response, "Prepare brief B")
        self.assertContains(response, "Internal Draft A")
        self.assertNotContains(response, "Shared Order B")
        self.assertContains(response, "Xavier Sample")  # client of an assigned case
        self.assertNotContains(response, "Yasmin Sample")

    def test_case_list_shows_only_assigned_cases(self):
        response = self.client.get(reverse("portal:advocate_cases"))
        self.assertContains(response, "CV-A/2026")
        self.assertNotContains(response, "CV-B/2026")

    def test_own_case_opens_other_case_is_404(self):
        own = self.client.get(reverse("portal:advocate_case", args=[self.case_a.pk]))
        self.assertContains(own, "Case Timeline")
        self.assertContains(own, "Xavier Sample")
        other = self.client.get(reverse("portal:advocate_case", args=[self.case_b.pk]))
        self.assertEqual(other.status_code, 404)

    def test_document_download_limited_to_assigned_cases(self):
        ok = self.client.get(reverse("portal:advocate_document", args=[self.doc_a_internal.pk]))
        self.assertEqual(ok.status_code, 200)
        self.assertIn("attachment", ok["Content-Disposition"])
        ok.close()
        other = self.client.get(reverse("portal:advocate_document", args=[self.doc_b_shared.pk]))
        self.assertEqual(other.status_code, 404)

    def test_admin_only_pages_are_forbidden(self):
        for url in staff_urls(self.case_a, self.doc_a_shared):
            if url == reverse("dashboard:home"):
                continue  # redirects to the advocate dashboard (tested elsewhere)
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_admin_only_actions_are_forbidden(self):
        posts = [
            reverse("cases:close", args=[self.case_a.pk]),
            reverse("notes:create", args=[self.case_a.pk]),
            reverse("tasks:complete", args=[self.task_a.pk]),
            reverse("documents:share", args=[self.doc_a_internal.pk]),
            reverse("portal:update_create", args=[self.case_a.pk]),
        ]
        for url in posts:
            with self.subTest(url=url):
                self.assertEqual(
                    self.client.post(url, {"body": "x", "title": "x"}).status_code, 403
                )
        self.case_a.refresh_from_db()
        self.assertNotEqual(self.case_a.status, "Closed")

    def test_django_admin_site_is_not_available(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_client_portal_is_forbidden(self):
        self.assertEqual(self.client.get(reverse("portal:client_dashboard")).status_code, 403)

    def test_sidebar_hides_staff_navigation(self):
        response = self.client.get(reverse("portal:advocate_dashboard"))
        self.assertContains(response, "My Cases")
        self.assertNotContains(response, "Quick Add")
        self.assertNotContains(response, f'href="{reverse("clients:list")}"')


class ClientRoleTests(PortalTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.client_user)

    def test_dashboard_shows_only_own_records(self):
        response = self.client.get(reverse("portal:client_dashboard"))
        self.assertContains(response, "Client Dashboard")
        self.assertContains(response, "Xavier Sample")
        self.assertContains(response, "CV-A/2026")
        self.assertNotContains(response, "CV-B/2026")
        self.assertContains(response, "Hearing confirmed")
        self.assertNotContains(response, "Other client update")
        self.assertContains(response, "Shared Order A")
        self.assertNotContains(response, "Shared Order B")
        self.assertContains(response, "Past Hearing History")

    def test_internal_information_is_never_shown(self):
        for url in (
            reverse("portal:client_dashboard"),
            reverse("portal:client_case", args=[self.case_a.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertNotContains(response, "CONFIDENTIAL-NOTE")
                self.assertNotContains(response, "INTERNAL-REMARK")
                self.assertNotContains(response, "SECRET-STRATEGY")
                self.assertNotContains(response, "Internal Draft A")
                self.assertNotContains(response, "Internal Notes")

    def test_internal_notes_urls_are_forbidden(self):
        self.assertEqual(
            self.client.get(reverse("notes:update", args=[self.note_a.pk])).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                reverse("notes:create", args=[self.case_a.pk]), {"body": "x"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("cases:detail", args=[self.case_a.pk])).status_code, 403
        )

    def test_other_clients_case_is_404(self):
        own = self.client.get(reverse("portal:client_case", args=[self.case_a.pk]))
        self.assertContains(own, "Your Advocate")
        other = self.client.get(reverse("portal:client_case", args=[self.case_b.pk]))
        self.assertEqual(other.status_code, 404)

    def test_only_shared_own_documents_can_be_downloaded(self):
        ok = self.client.get(reverse("portal:client_document", args=[self.doc_a_shared.pk]))
        self.assertEqual(ok.status_code, 200)
        ok.close()
        for document in (self.doc_a_internal, self.doc_b_shared):
            with self.subTest(document=document.title):
                url = reverse("portal:client_document", args=[document.pk])
                self.assertEqual(self.client.get(url).status_code, 404)
        staff_download = reverse("documents:download", args=[self.doc_a_shared.pk])
        self.assertEqual(self.client.get(staff_download).status_code, 403)

    def test_admin_and_advocate_pages_are_forbidden(self):
        urls = [u for u in staff_urls(self.case_a) if u != reverse("dashboard:home")]
        urls += [
            reverse("portal:advocate_dashboard"),
            reverse("portal:advocate_case", args=[self.case_a.pk]),
            reverse("portal:advocate_document", args=[self.doc_a_shared.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_deactivated_client_loses_access_immediately(self):
        self.client_user.is_active = False
        self.client_user.save()
        response = self.client.get(reverse("portal:client_dashboard"))
        self.assertEqual(response.status_code, 302)


class LoginFlowTests(PortalTestCase):
    def test_end_to_end_client_login_and_view(self):
        response = self.client.post(
            LOGIN, {"username": "xavier", "password": PASSWORD}, follow=True
        )
        self.assertContains(response, "Welcome, Xavier Sample")
        self.assertContains(response, "CV-A/2026")
