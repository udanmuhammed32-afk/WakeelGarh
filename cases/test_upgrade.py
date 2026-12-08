"""Tests for the case and profile improvements added in the feature upgrade."""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activity.testing import make_case, make_staff
from cases.models import CaseFile
from hearings.models import Hearing
from tasks.models import Task


class CasePriorityAndFilterTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())
        self.urgent = make_case("CR-1/2026", case_type="Criminal", priority="Urgent")
        self.normal = make_case(
            "CV-2/2026", advocate=self.urgent.advocate, client=self.urgent.client
        )

    def test_priority_defaults_to_normal(self):
        self.assertEqual(self.normal.priority, CaseFile.Priority.NORMAL)

    def test_list_filters_by_priority_status_and_type(self):
        url = reverse("cases:list")
        response = self.client.get(url, {"priority": "Urgent"})
        self.assertEqual(list(response.context["cases"]), [self.urgent])
        response = self.client.get(url, {"case_type": "Civil"})
        self.assertEqual(list(response.context["cases"]), [self.normal])
        response = self.client.get(url, {"status": "Closed"})
        self.assertEqual(list(response.context["cases"]), [])
        self.assertContains(response, "No cases match these filters.")
        response = self.client.get(url, {"priority": "NotAPriority"})
        self.assertEqual(len(response.context["cases"]), 2)  # unknown values are ignored

    def test_priority_badges_shown(self):
        response = self.client.get(reverse("cases:list"))
        self.assertContains(response, "lex-badge lex-badge-urgent")
        detail = self.client.get(reverse("cases:detail", args=[self.urgent.pk]))
        self.assertContains(detail, "Urgent priority")

    def test_case_detail_shows_documents_notes_tasks_and_timeline(self):
        Task.objects.create(
            title="Collect FIR copy", due_date=timezone.localdate(), case=self.urgent
        )
        response = self.client.get(reverse("cases:detail", args=[self.urgent.pk]))
        for text in [
            "Documents",
            "Internal Notes",
            "Open Tasks",
            "Collect FIR copy",
            "Case Timeline",
            "Case filed",
            "Case Information",
            "Hearing History",
            "Linked Legal Sections",
        ]:
            self.assertContains(response, text)


class ProfileTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())
        self.case = make_case()
        Hearing.objects.create(
            case=self.case,
            advocate=self.case.advocate,
            hearing_date=timezone.localdate() + datetime.timedelta(days=3),
            start_time=datetime.time(11),
            end_time=datetime.time(12),
            courtroom="Court Room 2",
        )

    def test_client_profile_lists_cases_and_hearings(self):
        response = self.client.get(reverse("clients:detail", args=[self.case.client_id]))
        self.assertEqual(list(response.context["client_cases"]), [self.case])
        self.assertEqual(response.context["active_case_count"], 1)
        self.assertEqual(len(response.context["client_hearings"]), 1)
        self.assertContains(response, "Associated Cases")
        self.assertContains(response, self.case.case_number)

    def test_advocate_profile_shows_workload(self):
        response = self.client.get(reverse("advocates:detail", args=[self.case.advocate_id]))
        self.assertEqual(response.context["active_case_count"], 1)
        self.assertEqual(response.context["upcoming_hearing_count"], 1)
        self.assertEqual(response.context["hearings_next_7_days"], 1)
        self.assertContains(response, "Court Room 2")

    def test_lists_show_case_counts(self):
        clients = self.client.get(reverse("clients:list"))
        self.assertEqual(clients.context["clients"][0].case_count, 1)
        advocates = self.client.get(reverse("advocates:list"))
        self.assertEqual(advocates.context["advocates"][0].active_case_count, 1)
