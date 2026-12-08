"""Tests for the hearing features added in the feature upgrade:
detail page, outcome status, Court Diary calendar and ?date= prefill."""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activity.models import ActivityLog
from activity.testing import make_case, make_staff
from hearings.models import Hearing

TODAY = timezone.localdate()


def make_hearing(case, days=0, hour=10, **extra):
    return Hearing.objects.create(
        case=case,
        advocate=case.advocate,
        hearing_date=TODAY + datetime.timedelta(days=days),
        start_time=datetime.time(hour),
        end_time=datetime.time(hour + 1),
        **extra,
    )


class HearingDetailAndStatusTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())
        self.case = make_case()

    def test_new_hearings_default_to_scheduled(self):
        self.assertEqual(make_hearing(self.case).status, Hearing.Status.SCHEDULED)

    def test_detail_page_shows_case_and_outcome_buttons(self):
        hearing = make_hearing(self.case, courtroom="Court Room 9")
        response = self.client.get(reverse("hearings:detail", args=[hearing.pk]))
        self.assertContains(response, "Court Room 9")
        self.assertContains(response, self.case.case_number)
        self.assertContains(response, "Mark Completed")

    def test_future_hearing_cannot_get_an_outcome(self):
        hearing = make_hearing(self.case, days=3)
        response = self.client.get(reverse("hearings:detail", args=[hearing.pk]))
        self.assertNotContains(response, "Mark Completed")
        self.client.post(reverse("hearings:status", args=[hearing.pk]), {"status": "Completed"})
        hearing.refresh_from_db()
        self.assertEqual(hearing.status, Hearing.Status.SCHEDULED)

    def test_mark_adjourned_updates_status_and_timeline(self):
        hearing = make_hearing(self.case, days=-1)
        response = self.client.post(
            reverse("hearings:status", args=[hearing.pk]), {"status": "Adjourned"}
        )
        self.assertRedirects(response, reverse("hearings:detail", args=[hearing.pk]))
        hearing.refresh_from_db()
        self.assertEqual(hearing.status, Hearing.Status.ADJOURNED)
        self.assertTrue(
            ActivityLog.objects.filter(
                action=ActivityLog.Action.HEARING_ADJOURNED, case=self.case
            ).exists()
        )
        page = self.client.get(self.case.get_absolute_url())
        self.assertContains(page, "Hearing adjourned")

    def test_status_requires_post_and_valid_value(self):
        hearing = make_hearing(self.case)
        url = reverse("hearings:status", args=[hearing.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url, {"status": "Cancelled"})
        hearing.refresh_from_db()
        self.assertEqual(hearing.status, Hearing.Status.SCHEDULED)

    def test_scheduling_through_view_is_logged(self):
        self.client.post(
            reverse("hearings:create"),
            {
                "case": self.case.pk,
                "advocate": self.case.advocate_id,
                "hearing_date": (TODAY + datetime.timedelta(days=4)).isoformat(),
                "start_time": "09:00",
                "end_time": "10:00",
            },
        )
        self.assertTrue(
            ActivityLog.objects.filter(action=ActivityLog.Action.HEARING_SCHEDULED).exists()
        )

    def test_date_query_prefills_hearing_date(self):
        day = TODAY + datetime.timedelta(days=5)
        response = self.client.get(reverse("hearings:create"), {"date": day.isoformat()})
        self.assertEqual(response.context["form"].initial["hearing_date"], day)
        response = self.client.get(reverse("hearings:create"), {"date": "not-a-date"})
        self.assertNotIn("hearing_date", response.context["form"].initial)

    def test_conflict_detection_still_blocks_overlap(self):
        make_hearing(self.case, days=2, hour=10)
        response = self.client.post(
            reverse("hearings:create"),
            {
                "case": self.case.pk,
                "advocate": self.case.advocate_id,
                "hearing_date": (TODAY + datetime.timedelta(days=2)).isoformat(),
                "start_time": "10:30",
                "end_time": "11:30",
            },
        )
        self.assertContains(response, "Scheduling conflict")
        self.assertEqual(Hearing.objects.count(), 1)


class CourtDiaryTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())
        self.case = make_case()

    def test_month_view_places_hearings_on_their_dates(self):
        hearing = make_hearing(self.case, days=0)
        response = self.client.get(reverse("hearings:calendar"))
        self.assertEqual(response.status_code, 200)
        days = [day for week in response.context["weeks"] for day in week]
        today_cell = next(day for day in days if day["date"] == TODAY)
        self.assertTrue(today_cell["is_today"])
        self.assertEqual(today_cell["hearings"], [hearing])
        self.assertContains(response, reverse("hearings:detail", args=[hearing.pk]))
        self.assertContains(response, "is-today")

    def test_week_and_day_views(self):
        make_hearing(self.case, days=0, courtroom="Room 3")
        week = self.client.get(reverse("hearings:calendar"), {"view": "week"})
        self.assertEqual(len(week.context["weeks"][0]), 7)
        day = self.client.get(
            reverse("hearings:calendar"), {"view": "day", "date": TODAY.isoformat()}
        )
        self.assertContains(day, "Room 3")
        empty_day = self.client.get(
            reverse("hearings:calendar"),
            {"view": "day", "date": (TODAY + datetime.timedelta(days=40)).isoformat()},
        )
        self.assertContains(empty_day, "No hearings on this day.")

    def test_past_and_upcoming_colours(self):
        past = make_hearing(self.case, days=-1)
        upcoming = make_hearing(self.case, days=1)
        self.assertEqual(past.timing, "past")
        self.assertEqual(upcoming.timing, "upcoming")

    def test_invalid_parameters_fall_back_to_this_month(self):
        response = self.client.get(reverse("hearings:calendar"), {"view": "year", "date": "x"})
        self.assertEqual(response.context["view"], "month")
        self.assertEqual(response.context["anchor"], TODAY)

    def test_calendar_links_to_schedule_with_date(self):
        response = self.client.get(reverse("hearings:calendar"))
        self.assertContains(response, f"{reverse('hearings:create')}?date={TODAY.isoformat()}")

    def test_calendar_requires_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("hearings:calendar")).status_code, 302)
