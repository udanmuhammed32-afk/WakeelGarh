"""Self-registration for clients and lawyers, role redirects and access rules."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from advocates.models import Advocate
from appointments.factories import PASSWORD, make_admin, make_client, make_lawyer
from clients.models import Client
from notifications.models import Notification

User = get_user_model()

CLIENT_DATA = {
    "full_name": "Sample Registrant",
    "username": "sample_registrant",
    "email": "registrant@example.test",
    "phone": "0300-1112223",
    "password1": PASSWORD,
    "password2": PASSWORD,
    "city": "Karachi",
    "address": "",
}

LAWYER_DATA = {
    "full_name": "Adv. Sample Applicant",
    "username": "sample_applicant",
    "email": "applicant@example.test",
    "phone": "0301-2223334",
    "password1": PASSWORD,
    "password2": PASSWORD,
    "bar_registration_number": "test-bar-9001",
    "experience_years": 5,
    "specialization": "Family Law",
    "city": "Islamabad",
    "address": "Office 5, Sample Plaza",
    "bio": "Fictional applicant.",
}


class ClientRegistrationTests(TestCase):
    def setUp(self):
        self.admin = make_admin()

    def test_client_registers_and_lands_on_dashboard(self):
        response = self.client.post(reverse("accounts:register_client"), CLIENT_DATA)
        self.assertRedirects(response, reverse("portal:client_dashboard"))
        user = User.objects.get(username="sample_registrant")
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password(PASSWORD))
        client = Client.objects.get(email="registrant@example.test")
        self.assertEqual((client.name, client.city), ("Sample Registrant", "Karachi"))
        self.assertEqual(user.profile.client, client)
        self.assertTrue(
            Notification.objects.filter(recipient=self.admin, event="client_registered").exists()
        )

    def test_password_mismatch_and_duplicate_email_rejected(self):
        bad = {**CLIENT_DATA, "password2": "Different-Pass-12"}
        response = self.client.post(reverse("accounts:register_client"), bad)
        self.assertEqual(response.status_code, 200)
        make_client("Existing", username="existing")
        dup = {**CLIENT_DATA, "email": "existing@example.test"}
        self.client.post(reverse("accounts:register_client"), dup)
        self.assertFalse(User.objects.filter(username="sample_registrant").exists())

    def test_weak_password_rejected(self):
        weak = {**CLIENT_DATA, "password1": "123", "password2": "123"}
        self.client.post(reverse("accounts:register_client"), weak)
        self.assertFalse(User.objects.filter(username="sample_registrant").exists())

    def test_no_public_admin_registration(self):
        self.client.post(reverse("accounts:register_client"), {**CLIENT_DATA, "is_staff": "on"})
        self.assertFalse(User.objects.get(username="sample_registrant").is_staff)
        self.assertEqual(self.client.get("/accounts/register/admin/").status_code, 404)

    def test_logged_in_user_cannot_open_registration(self):
        user, _ = make_client()
        self.client.force_login(user)
        response = self.client.get(reverse("accounts:register_client"))
        self.assertEqual(response.status_code, 302)


class LawyerRegistrationTests(TestCase):
    def setUp(self):
        self.admin = make_admin()

    def test_lawyer_registers_as_pending_and_is_not_listed(self):
        response = self.client.post(reverse("accounts:register_lawyer"), LAWYER_DATA)
        self.assertRedirects(response, reverse("portal:advocate_dashboard"))
        lawyer = Advocate.objects.get(bar_registration_number="TEST-BAR-9001")
        self.assertEqual(lawyer.verification_status, Advocate.Verification.PENDING)
        self.assertFalse(lawyer.is_bookable)
        self.assertNotIn(lawyer, Advocate.public_queryset())
        dashboard = self.client.get(reverse("portal:advocate_dashboard"))
        self.assertContains(dashboard, "Pending verification")
        self.assertTrue(
            Notification.objects.filter(recipient=self.admin, event="lawyer_registered").exists()
        )
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("lawyers:profile", args=[lawyer.pk])).status_code, 404
        )

    def test_duplicate_bar_number_rejected(self):
        make_lawyer(username="first")
        Advocate.objects.filter(user_profile__user__username="first").update(
            bar_registration_number="TEST-BAR-9001"
        )
        response = self.client.post(reverse("accounts:register_lawyer"), LAWYER_DATA)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")


class RoleRedirectAndAccessTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client_user, _ = make_client()
        self.lawyer_user, _ = make_lawyer()

    def test_login_redirects_by_role(self):
        cases = [
            (self.admin.username, reverse("dashboard:home")),
            (self.client_user.username, reverse("portal:client_dashboard")),
            (self.lawyer_user.username, reverse("portal:advocate_dashboard")),
        ]
        for username, target in cases:
            with self.subTest(username=username):
                response = self.client.post(
                    reverse("accounts:login"), {"username": username, "password": PASSWORD}
                )
                self.assertRedirects(response, target, fetch_redirect_response=False)
                self.client.post(reverse("accounts:logout"))

    def test_suspended_user_cannot_log_in(self):
        self.client_user.is_active = False
        self.client_user.save()
        response = self.client.post(
            reverse("accounts:login"),
            {"username": self.client_user.username, "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_clients_and_lawyers_cannot_open_admin_pages(self):
        admin_pages = [
            reverse("lawyers:verification"),
            reverse("clients:list"),
            reverse("accounts:users"),
            reverse("dashboard:reports"),
        ]
        for user in (self.client_user, self.lawyer_user):
            self.client.force_login(user)
            for url in admin_pages:
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)

    def test_client_cannot_open_lawyer_pages_and_vice_versa(self):
        self.client.force_login(self.client_user)
        for name in ("lawyers:availability", "appointments:schedule", "portal:advocate_dashboard"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        self.client.force_login(self.lawyer_user)
        for name in ("requirements:create", "lawyers:saved", "portal:client_dashboard"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)

    def test_logout_requires_post(self):
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.client.post(reverse("accounts:logout"))
        response = self.client.get(reverse("portal:client_dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_public_pages_open_for_visitors(self):
        for url in (
            "/",
            reverse("lawyers:directory"),
            reverse("accounts:register"),
            reverse("accounts:register_client"),
            reverse("accounts:register_lawyer"),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
