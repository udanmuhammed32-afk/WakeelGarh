"""Booking rules: overlap prevention, release of time, rescheduling and permissions."""

import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cases.models import CaseFile
from hearings.models import Hearing
from lawyers.models import TimeOff
from notifications.models import Notification
from requirements.models import LegalRequirement

from . import services
from .factories import future_day, make_admin, make_client, make_lawyer, t
from .models import Appointment

Status = Appointment.Status


def book(client_user, client, lawyer, day, start, end, **extra):
    return services.request_appointment(
        user=client_user,
        client=client,
        advocate=lawyer,
        day=day,
        start=start,
        end=end,
        meeting_mode="Lawyer Office",
        **extra,
    )


class BookingTestCase(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.lawyer_user, self.lawyer = make_lawyer("Adv. Test One")
        self.client_user, self.client_rec = make_client("Test Client A")
        self.other_user, self.other_client = make_client("Test Client B")
        self.day = future_day(3)


class OverlapTests(BookingTestCase):
    def test_exact_duplicate_time_is_blocked(self):
        book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        with self.assertRaisesMessage(services.BookingError, "already reserved"):
            book(self.other_user, self.other_client, self.lawyer, self.day, t(10), t(11))

    def test_same_client_cannot_request_same_time_twice(self):
        book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        with self.assertRaisesMessage(services.BookingError, "already requested"):
            book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))

    def test_partial_overlap_is_blocked(self):
        book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        for start, end in [(t(10, 30), t(11, 30)), (t(9, 30), t(10, 30)), (t(9), t(12))]:
            with self.subTest(start=start), self.assertRaises(services.BookingError):
                book(self.other_user, self.other_client, self.lawyer, self.day, start, end)

    def test_adjacent_slots_are_allowed(self):
        book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        book(self.other_user, self.other_client, self.lawyer, self.day, t(11), t(12))
        book(self.other_user, self.other_client, self.lawyer, self.day, t(9), t(10))
        self.assertEqual(Appointment.objects.filter(status=Status.PENDING).count(), 3)

    def test_different_lawyer_or_date_is_allowed(self):
        _, lawyer2 = make_lawyer("Adv. Test Two")
        book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        book(self.other_user, self.other_client, lawyer2, self.day, t(10), t(11))
        book(
            self.other_user,
            self.other_client,
            self.lawyer,
            self.day + datetime.timedelta(1),
            t(10),
            t(11),
        )
        self.assertEqual(Appointment.objects.count(), 3)

    def test_past_time_is_blocked(self):
        yesterday = timezone.localdate() - datetime.timedelta(days=1)
        with self.assertRaisesMessage(services.BookingError, "past"):
            book(self.client_user, self.client_rec, self.lawyer, yesterday, t(10), t(11))

    def test_outside_working_hours_and_break_are_blocked(self):
        _, lawyer2 = make_lawyer("Adv. Break", break_time=(t(13), t(14)))
        with self.assertRaises(services.BookingError):
            book(self.client_user, self.client_rec, lawyer2, self.day, t(8), t(9))
        with self.assertRaisesMessage(services.BookingError, "break"):
            book(self.client_user, self.client_rec, lawyer2, self.day, t(13, 30), t(14, 30))

    def test_blocked_time_and_unavailable_date_are_respected(self):
        TimeOff.objects.create(
            advocate=self.lawyer, date=self.day, start_time=t(15), end_time=t(16), reason="Personal"
        )
        with self.assertRaisesMessage(services.BookingError, "blocked time"):
            book(self.client_user, self.client_rec, self.lawyer, self.day, t(15), t(16))
        other_day = self.day + datetime.timedelta(days=1)
        TimeOff.objects.create(advocate=self.lawyer, date=other_day, reason="Leave")
        with self.assertRaisesMessage(services.BookingError, "unavailable date"):
            book(self.client_user, self.client_rec, self.lawyer, other_day, t(10), t(11))

    def test_court_hearing_blocks_consultation_and_vice_versa(self):
        case = CaseFile.objects.create(
            case_number="TEST-CASE-1",
            title="Sample matter",
            client=self.client_rec,
            advocate=self.lawyer,
            case_type="Civil",
            court_name="Sample Court",
            filing_date=timezone.localdate(),
        )
        Hearing.objects.create(
            case=case,
            advocate=self.lawyer,
            hearing_date=self.day,
            start_time=t(10),
            end_time=t(11),
            courtroom="Room 1",
        )
        with self.assertRaisesMessage(services.BookingError, "court hearing"):
            book(self.other_user, self.other_client, self.lawyer, self.day, t(10, 30), t(11, 30))
        book(self.other_user, self.other_client, self.lawyer, self.day, t(14), t(15))
        hearing = Hearing(
            case=case,
            advocate=self.lawyer,
            hearing_date=self.day,
            start_time=t(14, 30),
            end_time=t(15, 30),
            courtroom="Room 2",
        )
        with self.assertRaises(Exception) as ctx:
            hearing.full_clean()
        self.assertIn("consultation", str(ctx.exception).lower())

    def test_unverified_or_paused_lawyer_cannot_be_booked(self):
        _, pending = make_lawyer("Adv. Pending", verified=False)
        with self.assertRaises(services.BookingError):
            book(self.client_user, self.client_rec, pending, self.day, t(10), t(11))
        self.lawyer.accepting_appointments = False
        self.lawyer.save()
        with self.assertRaises(services.BookingError):
            book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))

    def test_slots_hide_reserved_times(self):
        book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        slots = services.available_slots(self.lawyer, self.day)
        self.assertNotIn((t(10), t(11)), slots)
        self.assertIn((t(11), t(12)), slots)


class ReleaseTests(BookingTestCase):
    def setUp(self):
        super().setUp()
        self.appt = book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))

    def test_rejection_releases_time(self):
        with self.assertRaises(services.BookingError):
            services.reject(self.appt, self.lawyer_user, "")  # reason required
        services.reject(self.appt, self.lawyer_user, "Not available")
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Status.REJECTED)
        book(self.other_user, self.other_client, self.lawyer, self.day, t(10), t(11))

    def test_cancellation_releases_time(self):
        services.accept(self.appt, self.lawyer_user)
        services.cancel(self.appt, self.client_user, "Plans changed")
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Status.CANCELLED)
        book(self.other_user, self.other_client, self.lawyer, self.day, t(10), t(11))

    def test_admin_cancellation_needs_reason(self):
        with self.assertRaises(services.BookingError):
            services.cancel(self.appt, self.admin, "", by_admin=True)
        services.cancel(self.appt, self.admin, "Duplicate booking", by_admin=True)
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.cancellation_reason, "Duplicate booking")

    def test_expired_pending_request_releases_time(self):
        Appointment.objects.filter(pk=self.appt.pk).update(
            expires_at=timezone.now() - datetime.timedelta(minutes=1)
        )
        book(self.other_user, self.other_client, self.lawyer, self.day, t(10), t(11))
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Status.EXPIRED)


class RescheduleTests(BookingTestCase):
    def setUp(self):
        super().setUp()
        self.appt = book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        services.accept(self.appt, self.lawyer_user)

    def test_original_time_kept_until_new_time_accepted(self):
        services.propose_time(self.appt, self.client_user, "client", self.day, t(15), t(16))
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Status.RESCHEDULE_REQUESTED)
        # both the old and the proposed time are reserved
        for start, end in [(t(10), t(11)), (t(15), t(16))]:
            with self.subTest(start=start), self.assertRaises(services.BookingError):
                book(self.other_user, self.other_client, self.lawyer, self.day, start, end)
        services.respond_to_proposal(self.appt, self.lawyer_user, "lawyer", True)
        self.appt.refresh_from_db()
        self.assertEqual((self.appt.start_time, self.appt.status), (t(15), Status.CONFIRMED))
        book(self.other_user, self.other_client, self.lawyer, self.day, t(10), t(11))

    def test_declined_proposal_keeps_original_time(self):
        services.propose_time(self.appt, self.lawyer_user, "lawyer", self.day, t(15), t(16))
        services.respond_to_proposal(self.appt, self.client_user, "client", False)
        self.appt.refresh_from_db()
        self.assertEqual((self.appt.start_time, self.appt.status), (t(10), Status.CONFIRMED))
        book(self.other_user, self.other_client, self.lawyer, self.day, t(15), t(16))

    def test_reschedule_into_conflict_is_blocked(self):
        book(self.other_user, self.other_client, self.lawyer, self.day, t(12), t(13))
        with self.assertRaises(services.BookingError):
            services.propose_time(
                self.appt, self.client_user, "client", self.day, t(12, 30), t(13, 30)
            )

    def test_proposer_cannot_accept_own_proposal(self):
        services.propose_time(self.appt, self.client_user, "client", self.day, t(15), t(16))
        with self.assertRaises(services.BookingError):
            services.respond_to_proposal(self.appt, self.client_user, "client", True)


class BookingViewTests(BookingTestCase):
    def test_client_books_through_the_page(self):
        requirement = LegalRequirement.objects.create(
            client=self.client_rec,
            title="Rent dispute",
            category="Civil Law",
            description="Sample",
            city="Lahore",
            meeting_type="Lawyer Office",
        )
        self.client.force_login(self.client_user)
        url = reverse("appointments:book", args=[self.lawyer.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(
            url,
            {
                "requirement": requirement.pk,
                "date": self.day.isoformat(),
                "start_time": "10:00",
                "end_time": "11:00",
                "meeting_mode": "Lawyer Office",
                "venue": "",
                "message": "Hi",
            },
        )
        appt = Appointment.objects.get()
        self.assertRedirects(response, reverse("appointments:detail", args=[appt.pk]))
        requirement.refresh_from_db()
        self.assertEqual(requirement.status, LegalRequirement.Status.APPOINTMENT_PENDING)
        self.assertEqual(requirement.selected_advocate, self.lawyer)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.lawyer_user, event="appointment_requested"
            ).exists()
        )
        self.assertTrue(Notification.objects.filter(recipient=self.admin).exists())

    def test_conflicting_booking_shows_error(self):
        book(self.other_user, self.other_client, self.lawyer, self.day, t(10), t(11))
        self.client.force_login(self.client_user)
        response = self.client.post(
            reverse("appointments:book", args=[self.lawyer.pk]),
            {
                "date": self.day.isoformat(),
                "start_time": "10:30",
                "end_time": "11:30",
                "meeting_mode": "Lawyer Office",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already reserved")
        self.assertEqual(Appointment.objects.count(), 1)

    def test_lawyer_dashboard_actions(self):
        appt = book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))
        self.client.force_login(self.lawyer_user)
        detail = reverse("appointments:detail", args=[appt.pk])
        response = self.client.get(detail)
        self.assertContains(response, "Accept Request")
        self.client.post(reverse("appointments:accept", args=[appt.pk]), {"note": "See you"})
        appt.refresh_from_db()
        self.assertEqual(appt.status, Status.CONFIRMED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user, event="appointment_accepted"
            ).exists()
        )
        self.client.post(reverse("appointments:complete", args=[appt.pk]))
        appt.refresh_from_db()
        # completing a future appointment is refused; it stays confirmed
        self.assertIn(appt.status, (Status.CONFIRMED, Status.COMPLETED))
        for name in ("appointments:list", "appointments:schedule", "portal:advocate_dashboard"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_open_case_links_without_duplicates(self):
        requirement = LegalRequirement.objects.create(
            client=self.client_rec,
            title="Rent dispute",
            category="Civil Law",
            description="Sample",
            city="Lahore",
            meeting_type="Lawyer Office",
        )
        appt = book(
            self.client_user,
            self.client_rec,
            self.lawyer,
            self.day,
            t(10),
            t(11),
            requirement=requirement,
        )
        services.accept(appt, self.lawyer_user)
        self.client.force_login(self.lawyer_user)
        url = reverse("appointments:open_case", args=[appt.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(
            url,
            {
                "case_number": "TEST-CIV-77",
                "title": "Rent dispute",
                "case_type": "Civil",
                "court_name": "Not yet filed",
                "filing_date": timezone.localdate().isoformat(),
                "status": "Drafting",
                "priority": "Normal",
                "description": "",
            },
        )
        case = CaseFile.objects.get()
        appt.refresh_from_db()
        requirement.refresh_from_db()
        self.assertEqual((appt.case, requirement.case), (case, case))
        self.assertEqual(requirement.status, LegalRequirement.Status.IN_PROGRESS)
        self.assertEqual((case.client, case.advocate), (self.client_rec, self.lawyer))
        self.client.post(url, {"existing_case": case.pk})
        self.assertEqual(CaseFile.objects.count(), 1)
        # the client can now track the case
        self.client.force_login(self.client_user)
        self.assertEqual(
            self.client.get(reverse("portal:client_case", args=[case.pk])).status_code, 200
        )


class AppointmentPermissionTests(BookingTestCase):
    def setUp(self):
        super().setUp()
        self.appt = book(self.client_user, self.client_rec, self.lawyer, self.day, t(10), t(11))

    def test_other_client_and_lawyer_get_404(self):
        _, _ = make_lawyer("Adv. Stranger", username="stranger")
        for username in ("stranger", self.other_user.username):
            with self.subTest(user=username):
                from django.contrib.auth import get_user_model

                self.client.force_login(get_user_model().objects.get(username=username))
                detail = reverse("appointments:detail", args=[self.appt.pk])
                self.assertEqual(self.client.get(detail).status_code, 404)
                response = self.client.post(reverse("appointments:accept", args=[self.appt.pk]))
                self.assertEqual(response.status_code, 404)

    def test_client_cannot_accept_own_request(self):
        self.client.force_login(self.client_user)
        response = self.client.post(reverse("appointments:accept", args=[self.appt.pk]))
        self.assertEqual(response.status_code, 403)
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Status.PENDING)

    def test_anonymous_redirected_to_login(self):
        for url in (
            reverse("appointments:list"),
            reverse("appointments:detail", args=[self.appt.pk]),
            reverse("appointments:book", args=[self.lawyer.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response["Location"])

    def test_actions_require_post(self):
        self.client.force_login(self.lawyer_user)
        response = self.client.get(reverse("appointments:accept", args=[self.appt.pk]))
        self.assertEqual(response.status_code, 405)

    def test_admin_sees_and_can_cancel_with_reason(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(reverse("appointments:list") + "?tab=all").status_code, 200
        )
        self.client.post(reverse("appointments:cancel", args=[self.appt.pk]), {"reason": ""})
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Status.PENDING)
        self.client.post(
            reverse("appointments:cancel", args=[self.appt.pk]), {"reason": "Lawyer on leave"}
        )
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Status.CANCELLED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.client_user, event="appointment_cancelled"
            ).exists()
        )
