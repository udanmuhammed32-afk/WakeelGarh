"""Stored notifications: recipients, read/unread, privacy and the polling feed."""

from django.test import TestCase
from django.urls import reverse

from appointments.factories import make_admin, make_client

from .models import Notification
from .services import Event, notify, notify_admins


class NotificationTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.user, _ = make_client()
        self.other, _ = make_client()
        notify([self.user], Event.ACCOUNT, "First", "hello", url="/portal/client/")
        notify([self.user], Event.ACCOUNT, "Second")
        notify([self.other], Event.ACCOUNT, "Not yours")

    def test_only_recipients_see_notifications(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("notifications:list"))
        self.assertContains(response, "First")
        self.assertNotContains(response, "Not yours")
        theirs = Notification.objects.get(title="Not yours")
        # Marking someone else's notification does nothing; opening it is a 404.
        self.client.post(reverse("notifications:read", args=[theirs.pk]))
        theirs.refresh_from_db()
        self.assertFalse(theirs.is_read)
        self.assertEqual(
            self.client.get(reverse("notifications:open", args=[theirs.pk])).status_code, 404
        )

    def test_feed_and_unread_count(self):
        self.client.force_login(self.user)
        data = self.client.get(reverse("notifications:feed")).json()
        self.assertEqual(data["unread_count"], 2)
        self.assertEqual(len(data["items"]), 2)

    def test_open_marks_read_and_redirects(self):
        self.client.force_login(self.user)
        first = Notification.objects.get(title="First")
        response = self.client.get(reverse("notifications:open", args=[first.pk]))
        self.assertRedirects(response, "/portal/client/", fetch_redirect_response=False)
        first.refresh_from_db()
        self.assertTrue(first.is_read)

    def test_mark_all_read(self):
        self.client.force_login(self.user)
        self.client.post(reverse("notifications:read_all"))
        self.assertFalse(Notification.objects.filter(recipient=self.user, is_read=False).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.other, is_read=False).exists())

    def test_notifications_persist_after_logout(self):
        self.client.force_login(self.user)
        self.client.post(reverse("accounts:logout"))
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("notifications:feed")).json()["unread_count"], 2)

    def test_admin_notifications_go_to_staff_only(self):
        notify_admins(Event.LAWYER_REGISTERED, "New lawyer")
        self.assertTrue(
            Notification.objects.filter(recipient=self.admin, title="New lawyer").exists()
        )
        self.assertFalse(
            Notification.objects.filter(recipient=self.user, title="New lawyer").exists()
        )

    def test_unsafe_redirect_url_is_ignored(self):
        notify([self.user], Event.ACCOUNT, "Evil", url="https://evil.example/")
        evil = Notification.objects.get(title="Evil")
        self.client.force_login(self.user)
        response = self.client.get(reverse("notifications:open", args=[evil.pk]))
        self.assertNotIn("evil.example", response.get("Location", ""))

    def test_anonymous_cannot_read_feed(self):
        self.assertEqual(self.client.get(reverse("notifications:feed")).status_code, 302)
