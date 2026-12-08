import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from advocates.models import Advocate
from clients.models import Client
from dashboard import services

from .domain import BaseCase, CivilCase, CriminalCase, build_case
from .forms import CaseFileForm
from .models import CaseFile

PASSWORD = "Str0ng-Test-Passw0rd!"


class CaseTestData(TestCase):
    """Shared fixtures: two clients, two advocates, three cases."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            "staffuser", password=PASSWORD, is_staff=True
        )
        cls.ahmed = Client.objects.create(name="Ahmed Raza", phone="0300-1234567", address="Lahore")
        cls.fatima = Client.objects.create(
            name="Fatima Khan", phone="0321-7654321", address="Karachi"
        )
        cls.sana = Advocate.objects.create(name="Adv. Sana Qureshi", phone="0300-1111111")
        cls.hamza = Advocate.objects.create(name="Adv. Hamza Javed", phone="0300-2222222")
        cls.criminal = CaseFile.objects.create(
            case_number="CR-101/2026",
            title="State vs Ahmed Raza",
            client=cls.ahmed,
            advocate=cls.sana,
            case_type=CaseFile.CaseType.CRIMINAL,
            court_name="Sessions Court Lahore",
            filing_date=datetime.date(2026, 1, 10),
        )
        cls.civil = CaseFile.objects.create(
            case_number="CV-202/2026",
            title="Khan vs Property Developers",
            client=cls.fatima,
            advocate=cls.hamza,
            case_type=CaseFile.CaseType.CIVIL,
            court_name="Civil Court Karachi",
            filing_date=datetime.date(2026, 2, 5),
        )
        cls.family = CaseFile.objects.create(
            case_number="FM-303/2026",
            title="Guardianship Petition",
            client=cls.fatima,
            advocate=cls.sana,
            case_type=CaseFile.CaseType.FAMILY,
            court_name="Family Court Karachi",
            filing_date=datetime.date(2026, 3, 1),
        )

    def form_data(self, **overrides):
        data = {
            "case_number": "CR-999/2026",
            "title": "New Case",
            "client": self.ahmed.pk,
            "advocate": self.sana.pk,
            "case_type": CaseFile.CaseType.CRIMINAL,
            "court_name": "Sessions Court Lahore",
            "filing_date": "2026-04-01",
            "description": "",
            "status": CaseFile.Status.FILED,
        }
        data.update(overrides)
        return data


# ---------------------------------------------------------------------------
# Model, relationships and validation
# ---------------------------------------------------------------------------
class CaseFileModelTests(CaseTestData):
    def test_case_creation_and_defaults(self):
        case = CaseFile.objects.get(case_number="CR-101/2026")
        self.assertEqual(str(case), "CR-101/2026 — State vs Ahmed Raza")
        self.assertEqual(case.status, CaseFile.Status.FILED)  # default status
        self.assertIsNotNone(case.created_at)
        self.assertEqual(case.get_absolute_url(), reverse("cases:detail", args=[case.pk]))

    def test_case_number_unique_in_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CaseFile.objects.create(
                case_number="CR-101/2026",
                title="Duplicate",
                client=self.ahmed,
                advocate=self.sana,
                case_type=CaseFile.CaseType.CIVIL,
                court_name="X",
                filing_date=datetime.date(2026, 1, 1),
            )

    def test_case_number_unique_ignoring_case_and_spaces(self):
        form = CaseFileForm(data=self.form_data(case_number="  cr-101/2026 "))
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors["case_number"], ["A case with this case number already exists."]
        )

    def test_case_number_normalised_to_upper_case(self):
        form = CaseFileForm(data=self.form_data(case_number=" cr-555/2026 "))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().case_number, "CR-555/2026")

    def test_client_relationship(self):
        self.assertEqual(self.criminal.client, self.ahmed)
        self.assertEqual(set(self.fatima.cases.all()), {self.civil, self.family})

    def test_advocate_relationship(self):
        self.assertEqual(self.civil.advocate, self.hamza)
        self.assertEqual(set(self.sana.cases.all()), {self.criminal, self.family})

    def test_client_and_advocate_with_cases_are_protected(self):
        with self.assertRaises(ProtectedError):
            self.ahmed.delete()
        with self.assertRaises(ProtectedError):
            self.hamza.delete()

    def test_future_filing_date_rejected(self):
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        form = CaseFileForm(data=self.form_data(filing_date=tomorrow.isoformat()))
        self.assertFalse(form.is_valid())
        self.assertIn("filing_date", form.errors)

    def test_required_fields(self):
        form = CaseFileForm(data={})
        self.assertFalse(form.is_valid())
        required = {
            "case_number",
            "title",
            "client",
            "advocate",
            "case_type",
            "court_name",
            "filing_date",
            "status",
        }
        self.assertEqual(set(form.errors), required)  # description is optional

    def test_invalid_choices_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CaseFile.objects.filter(pk=self.civil.pk).update(status="Lost")

    def test_close_method(self):
        self.assertTrue(self.civil.can_be_closed)
        self.assertTrue(self.civil.close())
        self.civil.refresh_from_db()
        self.assertTrue(self.civil.is_closed)
        self.assertFalse(self.civil.close())  # second call does nothing

    def test_full_clean_runs_model_rules(self):
        case = CaseFile(
            case_number="cr-101/2026",
            title="Dup",
            client=self.ahmed,
            advocate=self.sana,
            case_type="Criminal",
            court_name="X",
            filing_date=datetime.date(2026, 1, 1),
        )
        with self.assertRaises(ValidationError):
            case.full_clean()


# ---------------------------------------------------------------------------
# OOP: inheritance, polymorphism, encapsulation
# ---------------------------------------------------------------------------
class CaseOOPTests(CaseTestData):
    def test_inheritance(self):
        self.assertTrue(issubclass(CriminalCase, BaseCase))
        self.assertTrue(issubclass(CivilCase, BaseCase))
        criminal = self.criminal.as_case_object()
        self.assertIsInstance(criminal, CriminalCase)
        self.assertIsInstance(criminal, BaseCase)
        # Inherited, not redefined, in the subclass:
        self.assertNotIn("get_case_requirements", CriminalCase.__dict__)
        self.assertIn("Copy of the client's CNIC", criminal.get_case_requirements())

    def test_factory_picks_class_by_case_type(self):
        self.assertIs(type(build_case(self.criminal)), CriminalCase)
        self.assertIs(type(build_case(self.civil)), CivilCase)
        self.assertIs(type(build_case(self.family)), BaseCase)  # family uses the base class

    def test_every_subclass_matches_a_case_type(self):
        for case_class in BaseCase.__subclasses__():
            self.assertIn(case_class.case_type, CaseFile.CaseType.values)

    def test_polymorphism_same_call_different_result(self):
        objects = [c.as_case_object() for c in (self.criminal, self.civil, self.family)]
        requirements = [obj.get_case_requirements() for obj in objects]
        summaries = [obj.get_case_summary() for obj in objects]

        self.assertTrue(any("FIR" in r for r in requirements[0]))
        self.assertFalse(any("FIR" in r for r in requirements[1]))
        self.assertTrue(any("Plaint" in r for r in requirements[1]))
        self.assertEqual(requirements[2], list(BaseCase.COMMON_REQUIREMENTS))

        self.assertIn("Criminal prosecution", summaries[0])
        self.assertIn("Civil suit", summaries[1])
        self.assertIn("Family matter", summaries[2])
        self.assertEqual(len(set(summaries)), 3)

    def test_case_object_works_with_real_record(self):
        obj = self.criminal.as_case_object()
        self.assertIs(obj.case_file, self.criminal)
        self.assertIn("CR-101/2026", obj.get_case_summary())
        self.assertIn("Ahmed Raza", obj.get_case_summary())

    def test_encapsulated_record_is_read_only(self):
        obj = self.civil.as_case_object()
        with self.assertRaises(AttributeError):
            obj.case_file = self.criminal


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------
class CaseViewTests(CaseTestData):
    def setUp(self):
        self.client.force_login(self.staff)

    def test_pages_require_login(self):
        self.client.logout()
        pk = self.criminal.pk
        for url in [
            reverse("cases:list"),
            reverse("cases:create"),
            reverse("cases:detail", args=[pk]),
            reverse("cases:update", args=[pk]),
            reverse("cases:close", args=[pk]),
        ]:
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")
        response = self.client.post(reverse("cases:close", args=[pk]))
        self.assertEqual(response.status_code, 302)
        self.criminal.refresh_from_db()
        self.assertFalse(self.criminal.is_closed)

    def test_non_staff_forbidden(self):
        user = get_user_model().objects.create_user("plain", password=PASSWORD)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("cases:list")).status_code, 403)

    def test_list_page(self):
        response = self.client.get(reverse("cases:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Case Management")
        for text in [
            "CR-101/2026",
            "State vs Ahmed Raza",
            "Adv. Hamza Javed",
            "Civil Court Karachi",
        ]:
            self.assertContains(response, text)
        # Most recently filed first
        self.assertEqual(list(response.context["cases"]), [self.family, self.civil, self.criminal])

    def test_list_empty_state(self):
        CaseFile.objects.all().delete()
        response = self.client.get(reverse("cases:list"))
        self.assertContains(response, "No cases registered yet.")

    def search(self, query):
        response = self.client.get(reverse("cases:list"), {"q": query})
        return list(response.context["cases"])

    def test_search_by_case_number(self):
        self.assertEqual(self.search("cv-202"), [self.civil])

    def test_search_by_title(self):
        self.assertEqual(self.search("guardianship"), [self.family])

    def test_search_by_client_name(self):
        self.assertEqual(self.search("fatima"), [self.family, self.civil])

    def test_search_no_results(self):
        response = self.client.get(reverse("cases:list"), {"q": "zzz"})
        self.assertContains(response, "No cases match")

    def test_detail_page(self):
        response = self.client.get(reverse("cases:detail", args=[self.criminal.pk]))
        self.assertEqual(response.status_code, 200)
        for text in [
            "CR-101/2026",
            "State vs Ahmed Raza",
            "Ahmed Raza",
            "Adv. Sana Qureshi",
            "Sessions Court Lahore",
            "10 Jan 2026",
            "Criminal prosecution",
            "FIR",
            "Close Case",
            "Edit Case",
        ]:
            self.assertContains(response, text)

    def test_detail_404(self):
        self.assertEqual(self.client.get(reverse("cases:detail", args=[99999])).status_code, 404)

    def test_add_form_lists_existing_clients_and_advocates(self):
        response = self.client.get(reverse("cases:create"))
        self.assertContains(response, "Add New Case")
        self.assertContains(response, f'<option value="{self.ahmed.pk}">Ahmed Raza</option>')
        self.assertContains(response, f'<option value="{self.hamza.pk}">Adv. Hamza Javed</option>')
        self.assertNotContains(response, "A case needs a client and an advocate")

    def test_add_case_redirects_to_detail(self):
        response = self.client.post(reverse("cases:create"), self.form_data(), follow=True)
        case = CaseFile.objects.get(case_number="CR-999/2026")
        self.assertRedirects(response, reverse("cases:detail", args=[case.pk]))
        self.assertContains(response, "Case CR-999/2026 was added successfully.")

    def test_add_duplicate_case_number_shows_errors(self):
        response = self.client.post(
            reverse("cases:create"), self.form_data(case_number="CR-101/2026", title="Kept")
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A case with this case number already exists.")
        self.assertContains(response, "Please correct the errors below.")
        self.assertContains(response, 'value="Kept"')
        self.assertEqual(CaseFile.objects.count(), 3)

    def test_edit_case(self):
        url = reverse("cases:update", args=[self.civil.pk])
        response = self.client.get(url)
        self.assertContains(response, 'value="CV-202/2026"')
        self.assertContains(response, 'value="2026-02-05"')  # date prepopulated
        data = self.form_data(
            case_number="CV-202/2026",
            title="Khan vs Developers (amended)",
            client=self.fatima.pk,
            advocate=self.hamza.pk,
            case_type=CaseFile.CaseType.CIVIL,
            status=CaseFile.Status.ADJOURNED,
        )
        response = self.client.post(url, data, follow=True)
        self.assertRedirects(response, reverse("cases:detail", args=[self.civil.pk]))
        self.civil.refresh_from_db()
        self.assertEqual(self.civil.title, "Khan vs Developers (amended)")
        self.assertEqual(self.civil.status, CaseFile.Status.ADJOURNED)
        self.assertContains(response, "was updated successfully")

    def test_edit_uses_same_validation(self):
        url = reverse("cases:update", args=[self.civil.pk])
        response = self.client.post(url, self.form_data(case_number="CR-101/2026"))
        self.assertContains(response, "A case with this case number already exists.")
        self.civil.refresh_from_db()
        self.assertEqual(self.civil.case_number, "CV-202/2026")

    def test_close_get_only_confirms(self):
        response = self.client.get(reverse("cases:close", args=[self.criminal.pk]))
        self.assertContains(response, "Are you sure you want to close this case?")
        self.criminal.refresh_from_db()
        self.assertFalse(self.criminal.is_closed)

    def test_close_with_post(self):
        response = self.client.post(reverse("cases:close", args=[self.criminal.pk]), follow=True)
        self.assertRedirects(response, reverse("cases:detail", args=[self.criminal.pk]))
        self.criminal.refresh_from_db()
        self.assertEqual(self.criminal.status, CaseFile.Status.CLOSED)
        self.assertTrue(CaseFile.objects.filter(pk=self.criminal.pk).exists())  # not deleted
        self.assertContains(response, "has been closed")
        self.assertNotContains(response, "Close Case</a>")

    def test_close_already_closed(self):
        self.criminal.close()
        response = self.client.post(reverse("cases:close", args=[self.criminal.pk]), follow=True)
        self.assertContains(response, "was already closed")

    def test_close_requires_csrf(self):
        from django.test import Client as HttpClient

        csrf_client = HttpClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff)
        response = csrf_client.post(reverse("cases:close", args=[self.criminal.pk]))
        self.assertEqual(response.status_code, 403)

    def test_member2_client_delete_blocked_by_real_case(self):
        response = self.client.post(reverse("clients:delete", args=[self.ahmed.pk]), follow=True)
        self.assertContains(response, "cannot be deleted because case files are linked")
        self.assertTrue(Client.objects.filter(pk=self.ahmed.pk).exists())


# ---------------------------------------------------------------------------
# Dashboard integration
# ---------------------------------------------------------------------------
class CaseDashboardTests(CaseTestData):
    def setUp(self):
        self.client.force_login(self.staff)

    def total_cases(self):
        response = self.client.get(reverse("dashboard:home"))
        card = next(c for c in response.context["summary_cards"] if c["key"] == "cases")
        return card["count"], card["integrated"]

    def test_dashboard_finds_casefile(self):
        self.assertIs(services.get_module_model("cases"), CaseFile)

    def test_dashboard_case_count(self):
        self.assertEqual(self.total_cases(), (3, True))
        self.client.post(reverse("cases:create"), self.form_data())
        self.assertEqual(self.total_cases(), (4, True))
        self.criminal.close()  # closed cases are still registered cases
        self.assertEqual(self.total_cases(), (4, True))

    def test_navbar_cases_link_enabled(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, f'href="{reverse("cases:list")}"')
        self.assertNotContains(response, "Cases <small")


class CaseAdminTests(CaseTestData):
    def test_admin_changelist_search_and_filter(self):
        admin_user = get_user_model().objects.create_superuser("boss", password=PASSWORD)
        self.client.force_login(admin_user)
        url = reverse("admin:cases_casefile_changelist")
        response = self.client.get(url, {"q": "Fatima"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CV-202/2026")
        self.assertNotContains(response, "CR-101/2026")
        response = self.client.get(url, {"case_type__exact": "Criminal"})
        self.assertContains(response, "CR-101/2026")
        self.assertNotContains(response, "CV-202/2026")
        add = self.client.get(reverse("admin:cases_casefile_add"))
        self.assertEqual(add.status_code, 200)
