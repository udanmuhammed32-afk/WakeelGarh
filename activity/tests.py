import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activity.models import ActivityLog
from activity.services import build_case_timeline, log_activity
from activity.testing import make_case, make_staff
from cases.models import CaseFile
from clients.models import Client
from hearings.models import Hearing


class ActivityLogTests(TestCase):
    def setUp(self):
        self.staff = make_staff()
        self.client.force_login(self.staff)

    def test_log_activity_stores_user_object_and_case(self):
        case = make_case()
        entry = log_activity(self.staff, ActivityLog.Action.CASE_UPDATED, obj=case, case=case)
        self.assertEqual(entry.user, self.staff)
        self.assertEqual(entry.related_object, case)
        self.assertEqual(entry.case, case)
        self.assertEqual(entry.target_url, case.get_absolute_url())
        self.assertEqual(entry.icon, "bi-pencil-square")

    def test_anonymous_user_is_stored_as_none(self):
        from django.contrib.auth.models import AnonymousUser

        entry = log_activity(AnonymousUser(), ActivityLog.Action.CLIENT_ADDED, description="x")
        self.assertIsNone(entry.user)

    def test_no_activity_is_invented_for_existing_records(self):
        make_case()  # created directly, not through a view
        self.assertEqual(ActivityLog.objects.count(), 0)

    def test_adding_client_through_view_is_logged(self):
        self.client.post(
            reverse("clients:create"),
            {"name": "Log Test Client", "phone": "0300-5556667", "address": "Somewhere"},
        )
        entry = ActivityLog.objects.get()
        self.assertEqual(entry.action, ActivityLog.Action.CLIENT_ADDED)
        self.assertEqual(entry.related_object, Client.objects.get(name="Log Test Client"))
        self.assertEqual(entry.user, self.staff)

    def test_adding_advocate_through_view_is_logged(self):
        self.client.post(
            reverse("advocates:create"), {"name": "Adv. Logged", "phone": "0300-5556668"}
        )
        self.assertTrue(
            ActivityLog.objects.filter(action=ActivityLog.Action.ADVOCATE_ADDED).exists()
        )

    def test_activity_list_page(self):
        log_activity(self.staff, ActivityLog.Action.CLIENT_ADDED, description="Client “A” added")
        response = self.client.get(reverse("activity:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Client “A” added")
        filtered = self.client.get(reverse("activity:list"), {"action": "case_closed"})
        self.assertNotContains(filtered, "Client “A” added")

    def test_activity_list_requires_staff(self):
        self.client.logout()
        response = self.client.get(reverse("activity:list"))
        self.assertEqual(response.status_code, 302)


class CaseTimelineTests(TestCase):
    def setUp(self):
        self.staff = make_staff()
        self.client.force_login(self.staff)
        self.case = make_case()

    def test_new_case_timeline_shows_only_real_facts(self):
        titles = [event["title"] for event in build_case_timeline(self.case)]
        self.assertEqual(sorted(titles), ["Case created", "Case filed"])

    def test_timeline_includes_hearings_and_logged_events(self):
        Hearing.objects.create(
            case=self.case,
            advocate=self.case.advocate,
            hearing_date=timezone.localdate() + datetime.timedelta(days=2),
            start_time=datetime.time(10),
            end_time=datetime.time(11),
        )
        log_activity(
            self.staff,
            ActivityLog.Action.CASE_STATUS_CHANGED,
            obj=self.case,
            case=self.case,
            description="Status changed from Filed to Hearing.",
        )
        # Registration log entries are not repeated (the case record already shows it).
        log_activity(self.staff, ActivityLog.Action.CASE_REGISTERED, obj=self.case, case=self.case)
        titles = [event["title"] for event in build_case_timeline(self.case)]
        self.assertIn("Hearing scheduled", titles)
        self.assertIn("Case status changed", titles)
        self.assertEqual(titles.count("Case registered"), 0)
        # Newest first.
        whens = [event["when"] for event in build_case_timeline(self.case)]
        self.assertEqual(whens, sorted(whens, reverse=True))

    def test_case_update_and_close_are_logged_and_shown(self):
        data = {
            "case_number": self.case.case_number,
            "title": "Amended title",
            "client": self.case.client_id,
            "advocate": self.case.advocate_id,
            "case_type": "Civil",
            "court_name": "Civil Court Lahore",
            "filing_date": self.case.filing_date.isoformat(),
            "status": "Hearing",
            "priority": "Urgent",
        }
        self.client.post(reverse("cases:update", args=[self.case.pk]), data)
        actions = set(ActivityLog.objects.values_list("action", flat=True))
        self.assertEqual(
            actions,
            {ActivityLog.Action.CASE_UPDATED, ActivityLog.Action.CASE_STATUS_CHANGED},
        )
        self.client.post(reverse("cases:close", args=[self.case.pk]))
        self.assertTrue(ActivityLog.objects.filter(action=ActivityLog.Action.CASE_CLOSED).exists())

        response = self.client.get(reverse("cases:detail", args=[self.case.pk]))
        self.assertContains(response, "Case Timeline")
        self.assertContains(response, "Status changed from Filed to Hearing.")
        self.assertContains(response, "Case closed")

    def test_case_registration_is_logged(self):
        self.client.post(
            reverse("cases:create"),
            {
                "case_number": "CR-777/2026",
                "title": "State vs Example",
                "client": self.case.client_id,
                "advocate": self.case.advocate_id,
                "case_type": "Criminal",
                "court_name": "Sessions Court",
                "filing_date": timezone.localdate().isoformat(),
                "status": "Filed",
            },
        )
        new_case = CaseFile.objects.get(case_number="CR-777/2026")
        entry = ActivityLog.objects.get(action=ActivityLog.Action.CASE_REGISTERED)
        self.assertEqual(entry.case, new_case)
        self.assertEqual(new_case.priority, CaseFile.Priority.NORMAL)  # form default
