from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

PASSWORD = "Str0ng-Test-Passw0rd!"


class AuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.staff = User.objects.create_user("staffuser", password=PASSWORD, is_staff=True)
        cls.non_staff = User.objects.create_user("plainuser", password=PASSWORD, is_staff=False)

    def setUp(self):
        self.login_url = reverse("accounts:login")
        self.logout_url = reverse("accounts:logout")
        self.dashboard_url = reverse("dashboard:home")

    def test_login_page_loads(self):
        response = self.client.get(self.login_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/login.html")
        self.assertContains(response, "WakeelGarh")
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_valid_staff_user_can_log_in(self):
        response = self.client.post(self.login_url, {"username": "staffuser", "password": PASSWORD})
        self.assertRedirects(response, self.dashboard_url)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.staff.pk)

    def test_invalid_credentials_are_rejected(self):
        response = self.client.post(
            self.login_url, {"username": "staffuser", "password": "wrong-password"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid username or password")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_empty_form_shows_required_errors(self):
        response = self.client.post(self.login_url, {"username": "", "password": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.", count=2)

    def test_non_staff_user_cannot_log_in(self):
        response = self.client.post(self.login_url, {"username": "plainuser", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "does not have staff access")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_unauthenticated_user_cannot_access_dashboard(self):
        # "/" is the public landing page for visitors; it shows no chamber data.
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/landing.html")
        self.assertTemplateNotUsed(response, "dashboard/index.html")
        self.assertNotIn("summary_cards", response.context)

    def test_authenticated_staff_can_access_dashboard(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 200)

    def test_non_staff_user_cannot_access_dashboard(self):
        self.client.force_login(self.non_staff)
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 403)

    def test_logged_in_user_is_redirected_away_from_login_page(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.login_url)
        self.assertRedirects(response, self.dashboard_url)

    def test_logout_works_with_post(self):
        self.client.force_login(self.staff)
        response = self.client.post(self.logout_url)
        self.assertRedirects(response, self.login_url)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_rejects_get(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.logout_url)
        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_requires_csrf_token(self):
        from django.test import Client

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff)
        response = csrf_client.post(self.logout_url)
        self.assertEqual(response.status_code, 403)
        self.assertIn("_auth_user_id", csrf_client.session)

    def test_dashboard_not_accessible_after_logout(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)
        self.client.post(self.logout_url)
        response = self.client.get(self.dashboard_url)
        self.assertTemplateUsed(response, "dashboard/landing.html")
        self.assertTemplateNotUsed(response, "dashboard/index.html")

    def test_dashboard_is_not_cached_by_browser(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.dashboard_url)
        self.assertIn("no-store", response["Cache-Control"])
