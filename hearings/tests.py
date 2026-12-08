import datetime
from datetime import time

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from advocates.models import Advocate
from cases.models import CaseFile
from clients.models import Client
from dashboard import services as dashboard_services

from .forms import HearingForm
from .models import Hearing
from .services import ConflictDetector

PASSWORD = "Str0ng-Test-Passw0rd!"
TODAY = timezone.localdate()
FUTURE = TODAY + datetime.timedelta(days=7)


class HearingTestData(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            "staffuser", password=PASSWORD, is_staff=True
        )
        client = Client.objects.create(name="Ahmed Raza", phone="0300-1234567", address="Lahore")
        cls.sana = Advocate.objects.create(name="Adv. Sana Qureshi", phone="0300-1111111")
        cls.hamza = Advocate.objects.create(name="Adv. Hamza Javed", phone="0300-2222222")

        def case(number, advocate, title):
            return CaseFile.objects.create(
                case_number=number,
                title=title,
                client=client,
                advocate=advocate,
                case_type=CaseFile.CaseType.CIVIL,
                court_name="Civil Court Lahore",
                filing_date=datetime.date(2026, 1, 10),
            )

        cls.case_a = case("CV-1/2026", cls.sana, "Raza vs Builders")
        cls.case_b = case("CV-2/2026", cls.sana, "Raza vs Bank")
        cls.case_c = case("CV-3/2026", cls.hamza, "Raza vs Landlord")
        # Existing hearing: Sana, FUTURE, 10:00-11:00
        cls.existing = Hearing.objects.create(
            case=cls.case_a,
            advocate=cls.sana,
            hearing_date=FUTURE,
            start_time=time(10, 0),
            end_time=time(11, 0),
            courtroom="Court Room 4",
        )

    def data(self, **overrides):
        values = {
            "case": self.case_b.pk,
            "advocate": self.sana.pk,
            "hearing_date": FUTURE.isoformat(),
            "start_time": "14:00",
            "end_time": "15:00",
            "courtroom": "Court Room 2",
            "remarks": "",
        }
        values.update(overrides)
        return values


# ---------------------------------------------------------------------------
# 1-6 Model and form
# ---------------------------------------------------------------------------
class HearingModelTests(HearingTestData):
    def test_hearing_creation(self):
        self.assertEqual(Hearing.objects.count(), 1)
        self.assertIn("CV-1/2026", str(self.existing))
        self.assertIn("10:00-11:00", str(self.existing))

    def test_case_relationship(self):
        self.assertEqual(self.existing.case, self.case_a)
        self.assertEqual(list(self.case_a.hearings.all()), [self.existing])
        with self.assertRaises(ProtectedError):
            self.case_a.delete()

    def test_advocate_relationship(self):
        self.assertEqual(self.existing.advocate, self.sana)
        self.assertEqual(list(self.sana.hearings.all()), [self.existing])
        with self.assertRaises(ProtectedError):
            self.sana.delete()

    def test_required_fields(self):
        form = HearingForm(data={})
        self.assertFalse(form.is_valid())
        self.assertEqual(
            set(form.errors), {"case", "advocate", "hearing_date", "start_time", "end_time"}
        )

    def test_end_time_must_be_after_start_time(self):
        for start, end in [("15:00", "14:00"), ("15:00", "15:00")]:
            form = HearingForm(data=self.data(start_time=start, end_time=end))
            self.assertFalse(form.is_valid())
            self.assertEqual(form.errors["end_time"], ["End time must be later than start time."])

    def test_database_rejects_end_before_start(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Hearing.objects.create(
                case=self.case_b,
                advocate=self.sana,
                hearing_date=FUTURE,
                start_time=time(12, 0),
                end_time=time(11, 0),
            )

    def test_advocate_must_match_case_assignment(self):
        form = HearingForm(data=self.data(advocate=self.hamza.pk))
        self.assertFalse(form.is_valid())
        self.assertIn("is assigned to Adv. Sana Qureshi", form.errors["advocate"][0])

    def test_closed_case_cannot_get_new_hearing(self):
        self.case_b.close()
        form = HearingForm(data=self.data())
        self.assertFalse(form.is_valid())
        self.assertIn("case", form.errors)

    def test_valid_form_saves(self):
        form = HearingForm(data=self.data())
        self.assertTrue(form.is_valid(), form.errors)
        hearing = form.save()
        self.assertEqual(hearing.case, self.case_b)


# ---------------------------------------------------------------------------
# 7-14 ConflictDetector
# ---------------------------------------------------------------------------
class ConflictDetectorTests(HearingTestData):
    def check(self, start, end, advocate=None, date=FUTURE, exclude=None):
        return ConflictDetector.check_overlap(
            advocate or self.sana, date, start, end, exclude_hearing_id=exclude
        )

    def test_partial_overlap_detected(self):
        self.assertEqual(self.check(time(10, 30), time(11, 30)), [self.existing])
        self.assertEqual(self.check(time(9, 30), time(10, 30)), [self.existing])

    def test_different_advocate_no_conflict(self):
        self.assertEqual(self.check(time(10, 0), time(11, 0), advocate=self.hamza), [])

    def test_different_date_no_conflict(self):
        other_day = FUTURE + datetime.timedelta(days=1)
        self.assertEqual(self.check(time(10, 0), time(11, 0), date=other_day), [])

    def test_touching_boundaries_no_conflict(self):
        self.assertEqual(self.check(time(11, 0), time(12, 0)), [])  # starts when other ends
        self.assertEqual(self.check(time(9, 0), time(10, 0)), [])  # ends when other starts

    def test_contained_hearing_detected(self):
        self.assertEqual(self.check(time(10, 15), time(10, 45)), [self.existing])

    def test_containing_hearing_detected(self):
        self.assertEqual(self.check(time(9, 0), time(12, 0)), [self.existing])

    def test_identical_time_detected(self):
        self.assertTrue(ConflictDetector.has_conflict(self.sana, FUTURE, time(10, 0), time(11, 0)))

    def test_exclude_current_hearing_when_editing(self):
        self.assertEqual(self.check(time(10, 0), time(11, 0), exclude=self.existing.pk), [])

    def test_conflict_information_is_clear(self):
        text = ConflictDetector.describe(self.check(time(10, 30), time(11, 30))[0])
        self.assertIn("CV-1/2026", text)
        self.assertIn(f"{FUTURE:%d %b %Y}", text)
        self.assertIn("10:00-11:00", text)

    def test_conflicting_hearing_not_saved_by_form_or_model(self):
        form = HearingForm(data=self.data(start_time="10:30", end_time="11:30"))
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error("__all__", ConflictDetector.ERROR_CODE))
        hearing = Hearing(
            case=self.case_b,
            advocate=self.sana,
            hearing_date=FUTURE,
            start_time=time(10, 30),
            end_time=time(11, 30),
        )
        with self.assertRaises(ValidationError):
            hearing.full_clean()
        self.assertEqual(Hearing.objects.count(), 1)


# ---------------------------------------------------------------------------
# 15-19 Pages
# ---------------------------------------------------------------------------
class HearingViewTests(HearingTestData):
    def setUp(self):
        self.client.force_login(self.staff)

    def test_authentication_required(self):
        self.client.logout()
        for url in [
            reverse("hearings:list"),
            reverse("hearings:create"),
            reverse("hearings:update", args=[self.existing.pk]),
            reverse("hearings:delete", args=[self.existing.pk]),
        ]:
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")
        self.client.post(reverse("hearings:delete", args=[self.existing.pk]))
        self.assertTrue(Hearing.objects.filter(pk=self.existing.pk).exists())

    def test_non_staff_forbidden(self):
        user = get_user_model().objects.create_user("plain", password=PASSWORD)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("hearings:list")).status_code, 403)

    def test_list_page_upcoming_past_and_search(self):
        past = Hearing.objects.create(
            case=self.case_c,
            advocate=self.hamza,
            hearing_date=TODAY - datetime.timedelta(days=3),
            start_time=time(9, 0),
            end_time=time(9, 30),
        )
        soon = Hearing.objects.create(
            case=self.case_b,
            advocate=self.sana,
            hearing_date=TODAY,
            start_time=time(16, 0),
            end_time=time(16, 30),
        )
        url = reverse("hearings:list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["hearings"]), [soon, self.existing]
        )  # upcoming first
        for header in [
            "Case Number",
            "Case Title",
            "Start Time",
            "End Time",
            "Courtroom",
            "Remarks",
        ]:
            self.assertContains(response, header)
        self.assertContains(response, reverse("cases:detail", args=[self.case_a.pk]))  # View Case
        self.assertEqual(list(self.client.get(url, {"when": "past"}).context["hearings"]), [past])
        self.assertEqual(len(self.client.get(url, {"when": "all"}).context["hearings"]), 3)
        self.assertEqual(
            list(self.client.get(url, {"when": "all", "q": "landlord"}).context["hearings"]),
            [past],
        )
        self.assertEqual(
            list(self.client.get(url, {"q": "cv-1"}).context["hearings"]), [self.existing]
        )

    def test_add_page_and_preselection(self):
        response = self.client.get(reverse("hearings:create"))
        self.assertContains(response, "Schedule Hearing")
        self.assertContains(response, 'id="case-advocates"')
        response = self.client.get(reverse("hearings:create"), {"case": self.case_c.pk})
        form = response.context["form"]
        self.assertEqual(form.initial["case"], self.case_c)
        self.assertEqual(form.initial["advocate"], self.hamza.pk)

    def test_add_page_hides_closed_cases(self):
        self.case_c.close()
        response = self.client.get(reverse("hearings:create"))
        self.assertNotIn(self.case_c, response.context["form"].fields["case"].queryset)

    def test_add_hearing(self):
        response = self.client.post(reverse("hearings:create"), self.data(), follow=True)
        self.assertRedirects(response, reverse("hearings:list"))
        self.assertEqual(Hearing.objects.count(), 2)
        self.assertContains(response, "Hearing for case CV-2/2026 scheduled")

    def test_add_conflicting_hearing_shows_warning_and_is_not_saved(self):
        response = self.client.post(
            reverse("hearings:create"), self.data(start_time="10:30", end_time="11:30")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Hearing.objects.count(), 1)
        self.assertEqual(response.context["conflicts"], [self.existing])
        self.assertContains(response, "Scheduling conflict")
        self.assertContains(response, "already has another hearing during that time")
        self.assertContains(response, "CV-1/2026")
        self.assertContains(response, "10:00 AM")
        self.assertContains(response, 'value="10:30"')  # entered values kept to adjust

    def test_add_back_to_back_hearing_allowed(self):
        self.client.post(
            reverse("hearings:create"), self.data(start_time="11:00", end_time="12:00")
        )
        self.assertEqual(Hearing.objects.count(), 2)

    def test_edit_hearing_without_self_conflict(self):
        url = reverse("hearings:update", args=[self.existing.pk])
        response = self.client.get(url)
        self.assertContains(response, 'value="10:00"')
        data = self.data(
            case=self.case_a.pk, start_time="10:00", end_time="11:30", remarks="Extended"
        )
        response = self.client.post(url, data, follow=True)
        self.assertRedirects(response, reverse("hearings:list"))
        self.existing.refresh_from_db()
        self.assertEqual(self.existing.end_time, time(11, 30))
        self.assertContains(response, "was updated")

    def test_edit_runs_conflict_check(self):
        other = Hearing.objects.create(
            case=self.case_b,
            advocate=self.sana,
            hearing_date=FUTURE,
            start_time=time(13, 0),
            end_time=time(14, 0),
        )
        url = reverse("hearings:update", args=[other.pk])
        response = self.client.post(url, self.data(start_time="10:30", end_time="13:30"))
        self.assertEqual(response.context["conflicts"], [self.existing])
        other.refresh_from_db()
        self.assertEqual(other.start_time, time(13, 0))

    def test_delete_requires_post(self):
        url = reverse("hearings:delete", args=[self.existing.pk])
        response = self.client.get(url)
        self.assertContains(response, "Are you sure you want to delete this hearing?")
        self.assertTrue(Hearing.objects.filter(pk=self.existing.pk).exists())
        response = self.client.post(url, follow=True)
        self.assertRedirects(response, reverse("hearings:list"))
        self.assertFalse(Hearing.objects.filter(pk=self.existing.pk).exists())
        self.assertTrue(CaseFile.objects.filter(pk=self.case_a.pk).exists())
        self.assertTrue(Advocate.objects.filter(pk=self.sana.pk).exists())
        self.assertContains(response, "was deleted")

    def test_delete_requires_csrf(self):
        from django.test import Client as HttpClient

        csrf_client = HttpClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff)
        response = csrf_client.post(reverse("hearings:delete", args=[self.existing.pk]))
        self.assertEqual(response.status_code, 403)


# ---------------------------------------------------------------------------
# 20-21 Dashboard and case detail integration
# ---------------------------------------------------------------------------
class HearingIntegrationTests(HearingTestData):
    def setUp(self):
        self.client.force_login(self.staff)

    def test_dashboard_uses_real_hearing_model(self):
        self.assertIs(dashboard_services.get_module_model("hearings"), Hearing)

    def test_upcoming_hearings_on_dashboard(self):
        Hearing.objects.create(
            case=self.case_c,
            advocate=self.hamza,
            hearing_date=TODAY - datetime.timedelta(days=1),
            start_time=time(9, 0),
            end_time=time(10, 0),
            courtroom="Old Room",
        )
        today_hearing = Hearing.objects.create(
            case=self.case_b,
            advocate=self.sana,
            hearing_date=TODAY,
            start_time=time(9, 0),
            end_time=time(9, 30),
        )
        response = self.client.get(reverse("dashboard:home"))
        self.assertTrue(response.context["hearings_integrated"])
        self.assertEqual(
            list(response.context["upcoming_hearings"]), [today_hearing, self.existing]
        )
        card = next(c for c in response.context["summary_cards"] if c["key"] == "hearings")
        self.assertEqual((card["count"], card["integrated"]), (2, True))
        for text in [
            "CV-1/2026",
            "Raza vs Builders",
            "Adv. Sana Qureshi",
            "10:00 AM",
            "11:00 AM",
            "Court Room 4",
        ]:
            self.assertContains(response, text)
        self.assertContains(response, reverse("cases:detail", args=[self.case_a.pk]))
        self.assertNotContains(response, "Old Room")
        # Other dashboard counts still work
        counts = {c["key"]: c["count"] for c in response.context["summary_cards"]}
        self.assertEqual((counts["clients"], counts["advocates"], counts["cases"]), (1, 2, 3))

    def test_dashboard_empty_state(self):
        Hearing.objects.all().delete()
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, "No upcoming hearings.")

    def test_hearing_history_on_case_detail(self):
        earlier = Hearing.objects.create(
            case=self.case_a,
            advocate=self.sana,
            hearing_date=FUTURE - datetime.timedelta(days=30),
            start_time=time(9, 0),
            end_time=time(9, 30),
            remarks="Adjourned at request of other party",
        )
        response = self.client.get(reverse("cases:detail", args=[self.case_a.pk]))
        self.assertContains(response, "Hearing History")
        self.assertContains(response, "Adjourned at request of other party")
        self.assertContains(response, "Court Room 4")
        content = response.content.decode()
        self.assertLess(
            content.index(f"{earlier.hearing_date:%d %b %Y}"), content.index(f"{FUTURE:%d %b %Y}")
        )
        # Members 3 and 4 content is still there
        for text in [
            "Case Information",
            "Linked Legal Sections",
            "Edit Case",
            "Close Case",
            "Ahmed Raza",
        ]:
            self.assertContains(response, text)
        self.assertContains(response, f"{reverse('hearings:create')}?case={self.case_a.pk}")

    def test_case_without_hearings(self):
        response = self.client.get(reverse("cases:detail", args=[self.case_c.pk]))
        self.assertContains(response, "No hearings recorded for this case yet.")

    def test_navbar_link_enabled(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, f'href="{reverse("hearings:list")}"')
        self.assertNotContains(response, '<small class="lex-pending-tag">')

    def test_admin_changelist(self):
        admin_user = get_user_model().objects.create_superuser("boss", password=PASSWORD)
        self.client.force_login(admin_user)
        response = self.client.get(reverse("admin:hearings_hearing_changelist"), {"q": "CV-1"})
        self.assertContains(response, "Raza vs Builders")
