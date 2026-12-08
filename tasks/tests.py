import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activity.models import ActivityLog
from activity.testing import make_case, make_staff
from tasks.models import Task

TODAY = timezone.localdate()


def make_task(title="File reply", days=1, **extra):
    return Task.objects.create(title=title, due_date=TODAY + datetime.timedelta(days=days), **extra)


class TaskModelTests(TestCase):
    def test_open_overdue_and_completed_querysets(self):
        upcoming = make_task("Upcoming", days=2)
        overdue = make_task("Overdue", days=-1)
        done = make_task("Done", days=-3, status=Task.Status.COMPLETED)
        self.assertEqual(set(Task.objects.open()), {upcoming, overdue})
        self.assertEqual(list(Task.objects.overdue()), [overdue])
        self.assertEqual(list(Task.objects.completed()), [done])
        self.assertTrue(overdue.is_overdue)
        self.assertFalse(done.is_overdue)

    def test_mark_complete_sets_timestamp_once(self):
        task = make_task()
        self.assertTrue(task.mark_complete())
        self.assertIsNotNone(task.completed_at)
        self.assertFalse(task.mark_complete())

    def test_reopening_clears_completed_at(self):
        task = make_task(status=Task.Status.COMPLETED)
        self.assertIsNotNone(task.completed_at)
        task.status = Task.Status.PENDING
        task.save()
        self.assertIsNone(task.completed_at)


class TaskViewTests(TestCase):
    def setUp(self):
        self.staff = make_staff()
        self.client.force_login(self.staff)

    def test_list_filters(self):
        make_task("Upcoming task", days=2)
        make_task("Late task", days=-2, priority=Task.Priority.HIGH)
        make_task("Finished task", status=Task.Status.COMPLETED)
        pending = self.client.get(reverse("tasks:list"))
        self.assertContains(pending, "Upcoming task")
        self.assertContains(pending, "Late task")
        self.assertNotContains(pending, "Finished task")
        overdue = self.client.get(reverse("tasks:list"), {"show": "overdue"})
        self.assertContains(overdue, "Late task")
        self.assertNotContains(overdue, "Upcoming task")
        completed = self.client.get(reverse("tasks:list"), {"show": "completed"})
        self.assertContains(completed, "Finished task")
        high = self.client.get(reverse("tasks:list"), {"show": "all", "priority": "High"})
        self.assertContains(high, "Late task")
        self.assertNotContains(high, "Upcoming task")

    def test_create_from_case_prefills_case_and_advocate(self):
        case = make_case()
        response = self.client.get(reverse("tasks:create"), {"case": case.pk})
        self.assertEqual(response.context["form"].initial["case"], case)
        response = self.client.post(
            reverse("tasks:create"),
            {
                "title": "Prepare  brief",
                "case": case.pk,
                "advocate": case.advocate_id,
                "due_date": TODAY.isoformat(),
                "priority": "Medium",
                "status": "Pending",
            },
        )
        self.assertRedirects(response, reverse("tasks:list"))
        task = Task.objects.get()
        self.assertEqual(task.title, "Prepare brief")
        self.assertEqual(task.created_by, self.staff)

    def test_invalid_form_shows_errors(self):
        response = self.client.post(reverse("tasks:create"), {"title": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please correct the errors below.")

    def test_complete_requires_post_and_logs_activity(self):
        task = make_task(case=make_case())
        self.assertEqual(
            self.client.get(reverse("tasks:complete", args=[task.pk])).status_code, 405
        )
        response = self.client.post(reverse("tasks:complete", args=[task.pk]))
        self.assertRedirects(response, reverse("tasks:list"))
        task.refresh_from_db()
        self.assertTrue(task.is_completed)
        entry = ActivityLog.objects.get(action=ActivityLog.Action.TASK_COMPLETED)
        self.assertEqual(entry.case, task.case)

    def test_complete_ignores_external_next_url(self):
        task = make_task()
        response = self.client.post(
            reverse("tasks:complete", args=[task.pk]), {"next": "https://evil.example.com/"}
        )
        self.assertRedirects(response, reverse("tasks:list"))

    def test_delete_confirms_then_deletes_on_post(self):
        task = make_task()
        response = self.client.get(reverse("tasks:delete", args=[task.pk]))
        self.assertContains(response, "Are you sure you want to delete this task?")
        self.assertTrue(Task.objects.exists())
        self.client.post(reverse("tasks:delete", args=[task.pk]))
        self.assertFalse(Task.objects.exists())

    def test_dashboard_counts_pending_and_overdue_tasks(self):
        make_task("A", days=1)
        make_task("B", days=-1)
        make_task("C", status=Task.Status.COMPLETED)
        response = self.client.get(reverse("dashboard:home"))
        metrics = {card["key"]: card["count"] for card in response.context["metric_cards"]}
        self.assertEqual(metrics["pending_tasks"], 2)
        self.assertEqual(metrics["overdue_tasks"], 1)

    def test_pages_require_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("tasks:list")).status_code, 302)
