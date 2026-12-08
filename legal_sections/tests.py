import datetime
import io

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from advocates.models import Advocate
from cases.models import CaseFile
from clients.models import Client

from . import services
from .models import CaseLegalSection, LegalAct, LegalSection

PASSWORD = "Str0ng-Test-Passw0rd!"


class LegalTestData(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            "staffuser", password=PASSWORD, is_staff=True
        )
        cls.ppc = LegalAct.objects.create(
            name="Pakistan Penal Code, 1860", short_name="PPC", year=1860
        )
        cls.crpc = LegalAct.objects.create(
            name="Code of Criminal Procedure, 1898", short_name="CrPC", year=1898
        )
        cls.s420 = LegalSection.objects.create(
            act=cls.ppc,
            section_number="420",
            heading="Cheating and dishonestly inducing delivery of property",
            summary="Cheating that induces delivery of property.",
            keywords="fraud, deception",
        )
        cls.s34 = LegalSection.objects.create(
            act=cls.ppc,
            section_number="34",
            heading="Acts done by several persons in furtherance of common intention",
            summary="Joint liability.",
        )
        cls.s489f = LegalSection.objects.create(
            act=cls.ppc,
            section_number="489-f",
            heading="Dishonestly issuing a cheque",
            summary="Dishonoured cheque.",
            keywords="bounced cheque",
        )
        cls.s497 = LegalSection.objects.create(
            act=cls.crpc,
            section_number="497",
            heading="When bail may be taken in case of non-bailable offence",
            summary="Bail in non-bailable offences.",
            keywords="bail",
        )
        cls.inactive = LegalSection.objects.create(
            act=cls.crpc,
            section_number="999",
            heading="Hidden reference",
            summary="Inactive section.",
            is_active=False,
        )
        client = Client.objects.create(name="Ahmed Raza", phone="0300-1234567", address="Lahore")
        advocate = Advocate.objects.create(name="Adv. Sana Qureshi", phone="0300-1111111")
        cls.case = CaseFile.objects.create(
            case_number="CR-101/2026",
            title="State vs Ahmed Raza (fictional)",
            client=client,
            advocate=advocate,
            case_type=CaseFile.CaseType.CRIMINAL,
            court_name="Sessions Court Lahore",
            filing_date=datetime.date(2026, 1, 10),
        )

    def login(self):
        self.client.force_login(self.staff)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class LegalModelTests(LegalTestData):
    def test_legal_act_creation(self):
        self.assertEqual(str(self.ppc), "Pakistan Penal Code, 1860 (PPC)")
        self.assertEqual(self.ppc.get_absolute_url(), f"/legal-sections/act/{self.ppc.pk}/")

    def test_duplicate_act_short_name_rejected_case_insensitive(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            LegalAct.objects.create(name="Another", short_name="ppc", year=1900)
        act = LegalAct(name="Another", short_name="ppc", year=1900)
        with self.assertRaises(ValidationError):
            act.full_clean()

    def test_act_year_validation(self):
        with self.assertRaises(ValidationError):
            LegalAct(name="Bad", short_name="BAD", year=1200).full_clean()

    def test_legal_section_creation_and_act(self):
        self.assertEqual(
            str(self.s420), "PPC s.420 — Cheating and dishonestly inducing delivery of property"
        )
        self.assertEqual(self.s420.act, self.ppc)
        self.assertIn(self.s420, self.ppc.sections.all())
        self.assertNotIn(self.s497, self.ppc.sections.all())

    def test_section_number_normalised_and_sorted_naturally(self):
        self.assertEqual(self.s489f.section_number, "489-F")
        self.assertEqual(
            [s.section_number for s in self.ppc.sections.all()], ["34", "420", "489-F"]
        )

    def test_duplicate_section_in_same_act_prevented(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            LegalSection.objects.create(
                act=self.ppc, section_number="420", heading="x", summary="x"
            )
        duplicate = LegalSection(act=self.ppc, section_number="420", heading="x", summary="x")
        with self.assertRaisesMessage(ValidationError, "already has a section with this number"):
            duplicate.full_clean()

    def test_same_section_number_allowed_in_different_acts(self):
        section = LegalSection.objects.create(
            act=self.crpc, section_number="420", heading="Other", summary="x"
        )
        self.assertEqual(LegalSection.objects.filter(section_number="420").count(), 2)
        section.full_clean()  # no error

    def test_invalid_section_number(self):
        bad = LegalSection(act=self.ppc, section_number="abc", heading="x", summary="x")
        with self.assertRaises(ValidationError):
            bad.full_clean()

    def test_verified_section_needs_source_and_date(self):
        section = LegalSection(
            act=self.ppc, section_number="379", heading="x", summary="x", is_verified=True
        )
        with self.assertRaisesMessage(ValidationError, "official source URL"):
            section.full_clean()
        section.source_url = "https://pakistancode.gov.pk/"
        section.verified_on = datetime.date(2026, 12, 9)
        section.full_clean()
        self.assertIn("Verified against official source", section.reference_status)

    def test_section_used_by_case_cannot_be_deleted(self):
        CaseLegalSection.objects.create(case=self.case, legal_section=self.s420)
        with self.assertRaises(ProtectedError):
            self.s420.delete()


# ---------------------------------------------------------------------------
# Search service
# ---------------------------------------------------------------------------
class SearchServiceTests(LegalTestData):
    def search(self, query="", act=None):
        return set(services.search_sections(query, act.pk if act else None))

    def test_empty_query_returns_all_active(self):
        self.assertEqual(self.search(), {self.s420, self.s34, self.s489f, self.s497})

    def test_search_by_act_name(self):
        self.assertEqual(self.search("criminal procedure"), {self.s497})

    def test_search_by_abbreviation(self):
        self.assertEqual(self.search("crpc"), {self.s497})

    def test_search_by_section_number(self):
        self.assertEqual(self.search("420"), {self.s420})
        self.assertEqual(self.search("489-f"), {self.s489f})

    def test_search_by_heading_and_summary(self):
        self.assertEqual(self.search("common intention"), {self.s34})
        self.assertEqual(self.search("joint liability"), {self.s34})

    def test_search_by_keyword(self):
        self.assertEqual(self.search("bounced"), {self.s489f})
        self.assertEqual(self.search("BAIL"), {self.s497})

    def test_filter_by_act(self):
        self.assertEqual(self.search(act=self.ppc), {self.s420, self.s34, self.s489f})
        self.assertEqual(self.search("bail", act=self.ppc), set())

    def test_inactive_hidden(self):
        self.assertNotIn(self.inactive, self.search("hidden"))


# ---------------------------------------------------------------------------
# Browsing pages
# ---------------------------------------------------------------------------
class BrowsingViewTests(LegalTestData):
    def setUp(self):
        self.login()

    def test_pages_require_login(self):
        self.client.logout()
        urls = [
            reverse("legal_sections:list"),
            reverse("legal_sections:act_detail", args=[self.ppc.pk]),
            reverse("legal_sections:section_detail", args=[self.s420.pk]),
            reverse("legal_sections:search"),
            reverse("legal_sections:manage_case_sections", args=[self.case.pk]),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")

    def test_non_staff_forbidden(self):
        user = get_user_model().objects.create_user("plain", password=PASSWORD)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("legal_sections:list")).status_code, 403)

    def test_act_list(self):
        response = self.client.get(reverse("legal_sections:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pakistan Penal Code, 1860")
        self.assertContains(response, "View Sections")
        counts = {act.short_name: act.section_count for act in response.context["acts"]}
        self.assertEqual(counts, {"PPC": 3, "CrPC": 1})  # inactive section not counted

    def test_act_detail_lists_sections(self):
        response = self.client.get(reverse("legal_sections:act_detail", args=[self.ppc.pk]))
        self.assertEqual(list(response.context["sections"]), [self.s34, self.s420, self.s489f])
        for header in ["Section Number", "Heading", "Summary", "Act Name", "View Details"]:
            self.assertContains(response, header)
        self.assertNotContains(response, "When bail may be taken")

    def test_act_detail_404(self):
        response = self.client.get(reverse("legal_sections:act_detail", args=[999]))
        self.assertEqual(response.status_code, 404)

    def test_search_page(self):
        url = reverse("legal_sections:search")
        response = self.client.get(url, {"q": "cheque"})
        self.assertEqual(list(response.context["sections"]), [self.s489f])
        response = self.client.get(url, {"q": "", "act": self.crpc.pk})
        self.assertEqual(list(response.context["sections"]), [self.s497])
        response = self.client.get(url)
        self.assertEqual(len(response.context["sections"]), 4)
        response = self.client.get(url, {"q": "zzz"})
        self.assertContains(response, "No sections match your search.")

    def test_search_invalid_act_filter_handled(self):
        response = self.client.get(reverse("legal_sections:search"), {"act": "abc"})
        self.assertEqual(response.status_code, 200)

    def test_search_pagination_keeps_filters(self):
        for n in range(1000, 1025):
            LegalSection.objects.create(
                act=self.ppc, section_number=str(n), heading="Bulk", summary="bulk entry"
            )
        url = reverse("legal_sections:search")
        response = self.client.get(url, {"q": "bulk", "act": self.ppc.pk})
        self.assertEqual(len(response.context["sections"]), 20)
        self.assertContains(response, f"?q=bulk&amp;act={self.ppc.pk}&amp;page=2")

    def test_section_detail(self):
        self.s420.source_url = "https://pakistancode.gov.pk/example.pdf"
        self.s420.is_verified = True
        self.s420.verified_on = datetime.date(2026, 12, 9)
        self.s420.save()
        response = self.client.get(reverse("legal_sections:section_detail", args=[self.s420.pk]))
        for text in [
            "Legal Reference",
            "Pakistan Penal Code, 1860",
            "PPC",
            "1860",
            "Section 420",
            "Cheating and dishonestly inducing delivery of property",
            "fraud",
            "https://pakistancode.gov.pk/example.pdf",
            "Verified against official source on 09 Dec 2026",
            "not legal advice",
        ]:
            self.assertContains(response, text)

    def test_unverified_section_labelled(self):
        response = self.client.get(reverse("legal_sections:section_detail", args=[self.s34.pk]))
        self.assertContains(response, "Unverified")


# ---------------------------------------------------------------------------
# Linking sections to cases
# ---------------------------------------------------------------------------
class CaseLinkingTests(LegalTestData):
    def setUp(self):
        self.login()
        self.manage_url = reverse("legal_sections:manage_case_sections", args=[self.case.pk])

    def test_manage_page_lists_unlinked_sections(self):
        CaseLegalSection.objects.create(case=self.case, legal_section=self.s34)
        response = self.client.get(self.manage_url, {"q": "PPC"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.context["candidates"]), {self.s420, self.s489f})
        self.assertContains(response, "CR-101/2026")

    def test_manage_page_404_for_missing_case(self):
        url = reverse("legal_sections:manage_case_sections", args=[9999])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_link_sections_to_case(self):
        response = self.client.post(
            self.manage_url,
            {"sections": [self.s420.pk, self.s34.pk], "notes": "Advocate's initial assessment"},
            follow=True,
        )
        self.assertRedirects(response, reverse("cases:detail", args=[self.case.pk]))
        self.assertEqual(set(self.case.legal_sections.all()), {self.s420, self.s34})
        link = CaseLegalSection.objects.get(case=self.case, legal_section=self.s420)
        self.assertEqual(link.notes, "Advocate's initial assessment")
        self.assertContains(response, "Linked to case CR-101/2026")
        self.assertContains(response, "Linked Legal Sections")
        self.assertContains(response, "Advocate&#x27;s initial assessment")

    def test_duplicate_link_prevented(self):
        CaseLegalSection.objects.create(case=self.case, legal_section=self.s420, notes="first")
        response = self.client.post(self.manage_url, {"sections": [self.s420.pk]}, follow=True)
        self.assertEqual(CaseLegalSection.objects.filter(case=self.case).count(), 1)
        self.assertEqual(CaseLegalSection.objects.get().notes, "first")  # not overwritten
        self.assertContains(response, "Already linked (not duplicated)")
        with self.assertRaises(IntegrityError), transaction.atomic():
            CaseLegalSection.objects.create(case=self.case, legal_section=self.s420)

    def test_link_requires_selection(self):
        response = self.client.post(self.manage_url, {"sections": []})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Select at least one legal section to link.")
        self.assertFalse(CaseLegalSection.objects.exists())

    def test_only_existing_active_sections_can_be_linked(self):
        for bad in [99999, self.inactive.pk, "abc"]:
            response = self.client.post(self.manage_url, {"sections": [bad]})
            self.assertEqual(response.status_code, 200)
        self.assertFalse(CaseLegalSection.objects.exists())

    def test_linking_requires_csrf(self):
        from django.test import Client as HttpClient

        csrf_client = HttpClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff)
        response = csrf_client.post(self.manage_url, {"sections": [self.s420.pk]})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(CaseLegalSection.objects.exists())

    def test_remove_link_keeps_section(self):
        link = CaseLegalSection.objects.create(case=self.case, legal_section=self.s420)
        url = reverse("legal_sections:remove_case_section", args=[self.case.pk, link.pk])
        self.assertEqual(self.client.get(url).status_code, 405)  # GET never removes
        self.assertTrue(CaseLegalSection.objects.filter(pk=link.pk).exists())
        response = self.client.post(url, follow=True)
        self.assertRedirects(response, reverse("cases:detail", args=[self.case.pk]))
        self.assertFalse(CaseLegalSection.objects.filter(pk=link.pk).exists())
        self.assertTrue(LegalSection.objects.filter(pk=self.s420.pk).exists())
        self.assertContains(response, "Removed PPC s.420 from case CR-101/2026")

    def test_remove_link_of_other_case_is_404(self):
        link = CaseLegalSection.objects.create(case=self.case, legal_section=self.s420)
        url = reverse("legal_sections:remove_case_section", args=[self.case.pk + 1, link.pk])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_remove_requires_login(self):
        link = CaseLegalSection.objects.create(case=self.case, legal_section=self.s420)
        self.client.logout()
        url = reverse("legal_sections:remove_case_section", args=[self.case.pk, link.pk])
        self.client.post(url)
        self.assertTrue(CaseLegalSection.objects.filter(pk=link.pk).exists())


# ---------------------------------------------------------------------------
# Integration with Member 3's case detail page
# ---------------------------------------------------------------------------
class CaseDetailIntegrationTests(LegalTestData):
    def setUp(self):
        self.login()
        self.url = reverse("cases:detail", args=[self.case.pk])

    def test_case_detail_still_shows_member3_information(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        for text in [
            "CR-101/2026",
            "State vs Ahmed Raza (fictional)",
            "Ahmed Raza",
            "Adv. Sana Qureshi",
            "Sessions Court Lahore",
            "Criminal",
            "10 Jan 2026",
            "Filed",
            "Edit Case",
            "Close Case",
        ]:
            self.assertContains(response, text)

    def test_case_detail_shows_linked_sections_card(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Linked Legal Sections")
        self.assertContains(response, "No legal sections linked yet.")
        self.assertContains(
            response, reverse("legal_sections:manage_case_sections", args=[self.case.pk])
        )

        link = CaseLegalSection.objects.create(
            case=self.case, legal_section=self.s489f, notes="Cheque dispute"
        )
        response = self.client.get(self.url)
        self.assertContains(response, "s.489-F")
        self.assertContains(response, "Dishonestly issuing a cheque")
        self.assertContains(response, "Cheque dispute")
        self.assertContains(
            response, reverse("legal_sections:section_detail", args=[self.s489f.pk])
        )
        remove_url = reverse("legal_sections:remove_case_section", args=[self.case.pk, link.pk])
        self.assertContains(response, f'action="{remove_url}"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_navbar_link_enabled(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, f'href="{reverse("legal_sections:list")}"')
        self.assertNotContains(response, "Legal Sections <small")


# ---------------------------------------------------------------------------
# Reference data command and admin
# ---------------------------------------------------------------------------
class LoadLegalSectionsCommandTests(TestCase):
    def test_command_is_idempotent_and_never_links_cases(self):
        call_command("load_legal_sections", stdout=io.StringIO())
        acts, sections = LegalAct.objects.count(), LegalSection.objects.count()
        self.assertEqual(acts, 4)
        self.assertEqual(
            set(LegalAct.objects.values_list("short_name", flat=True)),
            {"PPC", "CrPC", "CPC", "Contract Act"},
        )
        self.assertTrue(sections > 0)
        self.assertFalse(LegalSection.objects.filter(is_verified=False).exists())
        for section in LegalSection.objects.all():
            section.full_clean()  # every seeded record passes model validation
            self.assertTrue(section.source_url.startswith("https://pakistancode.gov.pk/"))

        # A user edit must survive a re-run.
        s = LegalSection.objects.get(act__short_name="PPC", section_number="420")
        s.summary = "Edited by staff"
        s.save()
        call_command("load_legal_sections", stdout=io.StringIO())
        self.assertEqual((LegalAct.objects.count(), LegalSection.objects.count()), (acts, sections))
        s.refresh_from_db()
        self.assertEqual(s.summary, "Edited by staff")
        self.assertFalse(CaseLegalSection.objects.exists())


class LegalAdminTests(LegalTestData):
    def test_admin_pages_load(self):
        admin_user = get_user_model().objects.create_superuser("boss", password=PASSWORD)
        self.client.force_login(admin_user)
        CaseLegalSection.objects.create(case=self.case, legal_section=self.s420)
        for name in ["legalact", "legalsection", "caselegalsection"]:
            response = self.client.get(reverse(f"admin:legal_sections_{name}_changelist"))
            self.assertEqual(response.status_code, 200, name)
        response = self.client.get(
            reverse("admin:legal_sections_legalsection_changelist"), {"q": "cheque"}
        )
        self.assertContains(response, "Dishonestly issuing a cheque")
