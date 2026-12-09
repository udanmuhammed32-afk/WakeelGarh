"""Client <-> lawyer messages are only possible after an engagement, and stay private."""

from django.test import TestCase
from django.urls import reverse

from appointments import services
from appointments.factories import future_day, make_admin, make_client, make_lawyer, t
from notifications.models import Notification

from .models import Conversation, Message


class MessagingTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client_user, self.client_rec = make_client()
        self.lawyer_user, self.lawyer = make_lawyer()
        self.stranger, _ = make_client()
        self.appt = services.request_appointment(
            user=self.client_user,
            client=self.client_rec,
            advocate=self.lawyer,
            day=future_day(2),
            start=t(10),
            end=t(11),
            meeting_mode="Lawyer Office",
        )

    def test_messaging_locked_until_confirmed(self):
        self.client.force_login(self.client_user)
        self.client.get(reverse("messaging:start", args=[self.appt.pk]))
        self.assertFalse(Conversation.objects.exists())

    def test_conversation_flow(self):
        services.accept(self.appt, self.lawyer_user)
        self.client.force_login(self.client_user)
        response = self.client.get(reverse("messaging:start", args=[self.appt.pk]))
        conversation = Conversation.objects.get()
        self.assertRedirects(response, reverse("messaging:thread", args=[conversation.pk]))
        self.client.post(
            reverse("messaging:thread", args=[conversation.pk]),
            {"body": "Hello, I have the papers."},
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.lawyer_user, event="message_received"
            ).exists()
        )
        self.client.force_login(self.lawyer_user)
        inbox = self.client.get(reverse("messaging:inbox"))
        self.assertContains(inbox, "1 unread")
        thread = self.client.get(reverse("messaging:thread", args=[conversation.pk]))
        self.assertContains(thread, "I have the papers")
        self.assertIsNotNone(Message.objects.get().read_at)

    def test_outsiders_cannot_read(self):
        services.accept(self.appt, self.lawyer_user)
        conversation = Conversation.objects.create(client=self.client_rec, advocate=self.lawyer)
        url = reverse("messaging:thread", args=[conversation.pk])
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
