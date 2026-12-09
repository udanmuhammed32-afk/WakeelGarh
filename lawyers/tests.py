"""Lawyer verification, profiles, directory search, availability and favourites."""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from advocates.models import Advocate
from appointments.factories import future_day, make_admin, make_client, make_lawyer
from notifications.models import Notification

from .models import FavouriteLawyer, TimeOff, WeeklySchedule


class VerificationTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.lawyer_user, self.lawyer = make_lawyer("Adv. Pending One", verified=False)

    def test_admin_verifies_lawyer(self):
        self.client.force_login(self.admin)
        listing = self.client.get(reverse("lawyers:verification"))
        self.assertContains(listing, "Adv. Pending One")
        self.assertEqual(
            self.client.get(reverse("lawyers:review", args=[self.lawyer.pk])).status_code, 200
        )
        self.client.post(reverse("lawyers:decide", args=[self.lawyer.pk]), {"decision": "verify"})
        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.verification_status, Advocate.Verification.VERIFIED)
        self.assertIsNotNone(self.lawyer.verified_at)
        self.assertIn(self.lawyer, Advocate.public_queryset())
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.lawyer_user, event="lawyer_verification"
            ).exists()
        )

    def test_rejection_needs_note_and_resubmission_returns_to_pending(self):
        self.client.force_login(self.admin)
        url = reverse("lawyers:decide", args=[self.lawyer.pk])
        self.client.post(url, {"decision": "reject", "note": ""})
        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.verification_status, Advocate.Verification.PENDING)
        self.client.post(url, {"decision": "reject", "note": "Bar number could not be confirmed"})
        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.verification_status, Advocate.Verification.REJECTED)
        self.client.force_login(self.lawyer_user)
        dash = self.client.get(reverse("portal:advocate_dashboard"))
        self.assertContains(dash, "Bar number could not be confirmed")
        self.client.post(
            reverse("lawyers:edit_profile"),
            {
                "name": self.lawyer.name,
                "phone": "0301-7654321",
                "email": self.lawyer.email,
                "bar_registration_number": "TEST-BAR-FIXED",
                "specialization": "Civil Law",
                "experience_years": 9,
                "city": "Lahore",
                "address": "Office 3",
                "bio": "Updated",
            },
        )
        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.verification_status, Advocate.Verification.PENDING)
        self.assertEqual(self.lawyer.bar_registration_number, "TEST-BAR-FIXED")

    def test_lawyer_cannot_verify_self(self):
        self.client.force_login(self.lawyer_user)
        response = self.client.post(
            reverse("lawyers:decide", args=[self.lawyer.pk]), {"decision": "verify"}
        )
        self.assertEqual(response.status_code, 403)

    def test_suspended_lawyer_hidden_from_directory(self):
        _, verified = make_lawyer("Adv. Suspended")
        self.assertIn(verified, Advocate.public_queryset())
        verified.user_profile.user.is_active = False
        verified.user_profile.user.save()
        self.assertNotIn(verified, Advocate.public_queryset())


class DirectoryTests(TestCase):
    def setUp(self):
        _, self.family = make_lawyer(
            "Adv. Family Karachi", specialization="Family Law", city="Karachi"
        )
        _, self.criminal = make_lawyer(
            "Adv. Criminal Lahore", specialization="Criminal Law", city="Lahore"
        )
        _, self.pending = make_lawyer("Adv. Not Verified", verified=False)

    def test_search_filters(self):
        url = reverse("lawyers:directory")
        response = self.client.get(url)
        self.assertContains(response, "Adv. Family Karachi")
        self.assertNotContains(response, "Adv. Not Verified")
        response = self.client.get(url, {"specialization": "Family Law"})
        self.assertContains(response, "Adv. Family Karachi")
        self.assertNotContains(response, "Adv. Criminal Lahore")
        response = self.client.get(url, {"city": "lahore"})
        self.assertContains(response, "Adv. Criminal Lahore")
        self.assertNotContains(response, "Adv. Family Karachi")
        response = self.client.get(url, {"q": "Criminal"})
        self.assertContains(response, "Adv. Criminal Lahore")

    def test_profile_shows_slots_and_no_private_data(self):
        # The bar number is shown so clients can check it; the phone number is not public.
        response = self.client.get(reverse("lawyers:profile", args=[self.family.pk]))
        self.assertContains(response, "Adv. Family Karachi")
        self.assertContains(response, self.family.bar_registration_number)
        self.assertNotContains(response, self.family.phone)
        self.assertTrue(response.context["availability"])

    def test_favourites(self):
        user, client = make_client()
        self.client.force_login(user)
        self.client.post(reverse("lawyers:favourite", args=[self.family.pk]))
        self.assertTrue(
            FavouriteLawyer.objects.filter(client=client, advocate=self.family).exists()
        )
        self.assertContains(self.client.get(reverse("lawyers:saved")), "Adv. Family Karachi")
        self.client.post(reverse("lawyers:favourite", args=[self.family.pk]))
        self.assertFalse(FavouriteLawyer.objects.exists())


class AvailabilityTests(TestCase):
    def setUp(self):
        self.user, self.lawyer = make_lawyer("Adv. Hours")

    def post_week(self, **overrides):
        data = {"appointment_minutes": 30, "accepting_appointments": "on"}
        for day in range(7):
            data.update(
                {
                    f"d{day}-working": "on" if day < 5 else "",
                    f"d{day}-start_time": "10:00",
                    f"d{day}-end_time": "14:00",
                    f"d{day}-break_start": "12:00",
                    f"d{day}-break_end": "12:30",
                }
            )
        data.update(overrides)
        return self.client.post(reverse("lawyers:availability"), data)

    def test_lawyer_saves_weekly_schedule(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("lawyers:availability")).status_code, 200)
        response = self.post_week()
        self.assertRedirects(response, reverse("lawyers:availability"))
        self.assertEqual(WeeklySchedule.objects.filter(advocate=self.lawyer).count(), 5)
        self.lawyer.refresh_from_db()
        self.assertEqual(self.lawyer.appointment_minutes, 30)
        monday = WeeklySchedule.objects.get(advocate=self.lawyer, weekday=0)
        self.assertEqual(monday.break_start, datetime.time(12, 0))

    def test_invalid_hours_rejected(self):
        self.client.force_login(self.user)
        response = self.post_week(**{"d0-end_time": "09:00"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            WeeklySchedule.objects.get(advocate=self.lawyer, weekday=0).end_time,
            datetime.time(17, 0),
        )

    def test_block_and_unblock_time(self):
        self.client.force_login(self.user)
        day = future_day(5)
        self.client.post(
            reverse("lawyers:time_off_add"),
            {"date": day.isoformat(), "start_time": "", "end_time": "", "reason": "Leave"},
        )
        block = TimeOff.objects.get(advocate=self.lawyer)
        self.assertTrue(block.is_full_day)
        from appointments.services import available_slots

        self.assertEqual(available_slots(self.lawyer, day), [])
        self.client.post(reverse("lawyers:time_off_delete", args=[block.pk]))
        self.assertFalse(TimeOff.objects.exists())

    def test_past_block_rejected(self):
        self.client.force_login(self.user)
        past = timezone.localdate() - datetime.timedelta(days=2)
        self.client.post(reverse("lawyers:time_off_add"), {"date": past.isoformat()})
        self.assertFalse(TimeOff.objects.exists())
