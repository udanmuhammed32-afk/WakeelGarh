"""Tests for the redesigned dashboard, global search, reports and navigation."""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activity.models import ActivityLog
from activity.services import log_activity
from activity.testing import make_case, make_staff
from hearings.models import Hearing
from legal_sections.models import LegalAct, LegalSection

TODAY = timezone.localdate()


class DashboardUpgradeTests(TestCase):
    def setUp(self):
        self.staff = make_staff()
        self.client.force_login(self.staff)

    def test_metric_cards_and_charts_use_real_counts(self):
        open_case = make_case("CV-1/2026", priority="Urgent")
        make_case(
            "CR-2/2026",
            advocate=open_case.advocate,
            client=open_case.client,
            case_type="Criminal",
            status="Closed",
        )
        response = self.client.get(reverse("dashboard:home"))
        metrics = {card["key"]: card["count"] for card in response.context["metric_cards"]}
        self.assertEqual(metrics["active_cases"], 1)
        self.assertEqual(metrics["closed_cases"], 1)

        charts = response.context["charts"]
        by_status = {bar["label"]: bar["count"] for bar in charts["by_status"]}
        self.assertEqual(by_status["Filed"], 1)
        self.assertEqual(by_status["Closed"], 1)
        by_type = {bar["label"]: bar["count"] for bar in charts["by_type"]}
        self.assertEqual(by_type, {"Criminal": 1, "Civil": 1, "Family": 0})
        self.assertEqual(len(charts["monthly"]), 6)
        self.assertEqual(sum(bar["count"] for bar in charts["monthly"]), 2)
        workload = {bar["label"]: bar["count"] for bar in charts["workload"]}
        self.assertEqual(workload["Adv. Fictional"], 1)  # closed case not counted

    def test_todays_hearings_recent_records_and_activity(self):
        case = make_case()
        Hearing.objects.create(
            case=case,
            advocate=case.advocate,
            hearing_date=TODAY,
            start_time=datetime.time(9),
            end_time=datetime.time(10),
            courtroom="Court Room 1",
        )
        log_activity(
            self.staff,
            ActivityLog.Action.CASE_UPDATED,
            obj=case,
            case=case,
            description="Updated: Case Title.",
        )
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(len(response.context["todays_hearings"]), 1)
        self.assertEqual(response.context["recent_cases"], [case])
        self.assertEqual(response.context["recent_clients"], [case.client])
        self.assertContains(response, "Today's Hearings")
        self.assertContains(response, "Updated: Case Title.")
        self.assertContains(response, "Quick")

    def test_empty_dashboard_shows_empty_states(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, "No hearings today.")
        self.assertContains(response, "No activity recorded yet.")
        self.assertContains(response, "No pending tasks.")


class NavigationTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())

    def test_breadcrumbs_and_active_sidebar_item(self):
        case = make_case()
        response = self.client.get(reverse("cases:update", args=[case.pk]))
        crumbs = [crumb["label"] for crumb in response.context["breadcrumbs"]]
        self.assertEqual(crumbs, ["Dashboard", "Cases", "Edit"])
        self.assertEqual(response.context["nav_key"], "cases")
        calendar = self.client.get(reverse("hearings:calendar"))
        self.assertEqual(calendar.context["nav_key"], "calendar")

    def test_dashboard_has_no_breadcrumbs(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.context["breadcrumbs"], [])

    def test_sidebar_links_and_logout_form(self):
        response = self.client.get(reverse("dashboard:home"))
        for name in [
            "tasks:list",
            "documents:list",
            "courts:list",
            "hearings:calendar",
            "dashboard:reports",
            "activity:list",
        ]:
            self.assertContains(response, f'href="{reverse(name)}"')
        self.assertContains(response, f'action="{reverse("accounts:logout")}"')

    def test_messages_render_as_toasts(self):
        response = self.client.post(
            reverse("clients:create"),
            {"name": "Toast Client", "phone": "0300-1231234", "address": "x"},
            follow=True,
        )
        self.assertContains(response, "lex-toast lex-toast-success")
        self.assertContains(response, "Toast Client")


class GlobalSearchTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())
        self.case = make_case("CR-919/2026", title="State vs Searchable")
        act = LegalAct.objects.create(name="Fictional Test Act, 2001", short_name="FTA", year=2001)
        LegalSection.objects.create(
            act=act, section_number="7", heading="Searchable heading", summary="Summary text"
        )

    def test_results_grouped_by_category(self):
        response = self.client.get(reverse("dashboard:search"), {"q": "searchable"})
        groups = {group["key"]: group["total"] for group in response.context["groups"]}
        self.assertEqual(groups["cases"], 1)
        self.assertEqual(groups["sections"], 1)
        self.assertEqual(groups["clients"], 0)
        self.assertContains(response, reverse("cases:detail", args=[self.case.pk]))

    def test_search_finds_clients_advocates_acts_and_hearings(self):
        Hearing.objects.create(
            case=self.case,
            advocate=self.case.advocate,
            hearing_date=TODAY,
            start_time=datetime.time(9),
            end_time=datetime.time(10),
            courtroom="Room Searchable",
        )
        totals = {
            group["key"]: group["total"]
            for group in self.client.get(reverse("dashboard:search"), {"q": "Fictional"}).context[
                "groups"
            ]
        }
        self.assertEqual(totals["clients"], 1)
        self.assertEqual(totals["advocates"], 1)
        self.assertEqual(totals["acts"], 1)
        hearing_total = {
            group["key"]: group["total"]
            for group in self.client.get(
                reverse("dashboard:search"), {"q": "Room Searchable"}
            ).context["groups"]
        }["hearings"]
        self.assertEqual(hearing_total, 1)

    def test_short_or_empty_query(self):
        response = self.client.get(reverse("dashboard:search"), {"q": "a"})
        self.assertContains(response, "at least 2 characters")
        response = self.client.get(reverse("dashboard:search"), {"q": "zzzz-no-match"})
        self.assertContains(response, "Nothing matches")

    def test_search_requires_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("dashboard:search")).status_code, 302)


class ReportsTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())

    def test_reports_page_contains_all_sections(self):
        case = make_case(status="Decided")
        response = self.client.get(reverse("dashboard:reports"))
        self.assertEqual(response.status_code, 200)
        for heading in [
            "Cases by Status",
            "Cases by Type",
            "Clients List",
            "Advocates and Active Case Counts",
            "Upcoming Hearing Schedule",
            "Decided and Closed Cases",
            "Print Reports",
        ]:
            self.assertContains(response, heading)
        self.assertEqual(response.context["total_cases"], 1)
        self.assertIn(case, list(response.context["finished_cases"]))
        decided = next(r for r in response.context["cases_by_status"] if r["label"] == "Decided")
        self.assertEqual((decided["count"], decided["pct"]), (1, 100))

    def test_reports_require_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("dashboard:reports")).status_code, 302)
