"""Multi-role login, redirects and user account management."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from accounts.permissions import get_user_role
from activity.testing import PASSWORD
from advocates.models import Advocate
from clients.models import Client
from portal.testing import RoleFixtures, make_login

NEW_PASSWORD = "An0ther-Str0ng-Pass!"
LOGIN = reverse("accounts:login")


class RoleLoginTests(RoleFixtures, TestCase):
    def login(self, username, password=PASSWORD):
        return self.client.post(LOGIN, {"username": username, "password": password})

    def test_each_role_lands_on_its_own_dashboard(self):
        cases = [
            ("chamber_admin", "dashboard:home"),
            ("amna", "portal:advocate_dashboard"),
            ("xavier", "portal:client_dashboard"),
        ]
        for username, url_name in cases:
            with self.subTest(username=username):
                self.client.logout()
                self.assertRedirects(self.login(username), reverse(url_name))

    def test_roles_are_detected(self):
        self.assertEqual(get_user_role(self.admin), "admin")
        self.assertEqual(get_user_role(self.advocate_user), "advocate")
        self.assertEqual(get_user_role(self.client_user), "client")

    def test_user_without_role_still_cannot_log_in(self):
        get_user_model().objects.create_user("nobody", password=PASSWORD)
        response = self.login("nobody")
        self.assertContains(response, "does not have staff access")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_deactivated_account_cannot_log_in(self):
        self.client_user.is_active = False
        self.client_user.save()
        response = self.login("xavier")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_refused_when_linked_record_was_deleted(self):
        orphan_client = Client.objects.create(name="Temp", phone="0300-3000001", address="x")
        make_login("orphan", UserProfile.Role.CLIENT, orphan_client)
        orphan_client.delete()  # profile link becomes NULL
        response = self.login("orphan")
        self.assertContains(response, "does not have staff access")

    def test_portal_users_opening_root_go_to_their_dashboard(self):
        self.client.force_login(self.advocate_user)
        self.assertRedirects(self.client.get("/"), reverse("portal:advocate_dashboard"))
        self.client.force_login(self.client_user)
        self.assertRedirects(self.client.get("/"), reverse("portal:client_dashboard"))

    def test_logged_in_portal_user_is_sent_away_from_login_page(self):
        self.client.force_login(self.client_user)
        self.assertRedirects(self.client.get(LOGIN), reverse("portal:client_dashboard"))

    def test_role_home_redirects(self):
        self.client.force_login(self.advocate_user)
        self.assertRedirects(
            self.client.get(reverse("accounts:home")), reverse("portal:advocate_dashboard")
        )

    def test_logout_works_for_portal_user(self):
        self.client.force_login(self.client_user)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), LOGIN)
        response = self.client.get(reverse("portal:client_dashboard"))
        self.assertRedirects(response, f"{LOGIN}?next={reverse('portal:client_dashboard')}")


class PasswordChangeTests(RoleFixtures, TestCase):
    def test_user_changes_own_password(self):
        self.client.force_login(self.client_user)
        url = reverse("accounts:password_change")
        self.assertContains(self.client.get(url), "Change Password")
        response = self.client.post(
            url,
            {
                "old_password": PASSWORD,
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )
        self.assertRedirects(response, reverse("accounts:password_change_done"))
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.check_password(NEW_PASSWORD))

    def test_wrong_old_password_is_rejected(self):
        self.client.force_login(self.advocate_user)
        response = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": "wrong", "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        self.advocate_user.refresh_from_db()
        self.assertTrue(self.advocate_user.check_password(PASSWORD))

    def test_password_change_requires_login(self):
        url = reverse("accounts:password_change")
        self.assertRedirects(self.client.get(url), f"{LOGIN}?next={url}")


class AccountManagementTests(RoleFixtures, TestCase):
    def setUp(self):
        self.client.force_login(self.admin)

    def create(self, role, record, username="newlogin", **overrides):
        data = {
            "username": username,
            "email": "",
            "record": record.pk,
            "password1": NEW_PASSWORD,
            "password2": NEW_PASSWORD,
        }
        data.update(overrides)
        return self.client.post(reverse("accounts:user_create", args=[role]), data)

    def test_admin_sees_account_list(self):
        response = self.client.get(reverse("accounts:users"))
        self.assertContains(response, "amna")
        self.assertContains(response, "xavier")
        self.assertContains(response, "User Accounts")

    def test_admin_creates_advocate_login_with_hashed_password(self):
        response = self.create("advocate", self.adv_b)
        self.assertRedirects(response, reverse("accounts:users"))
        user = get_user_model().objects.get(username="newlogin")
        self.assertFalse(user.is_staff)
        self.assertNotEqual(user.password, NEW_PASSWORD)
        self.assertTrue(user.check_password(NEW_PASSWORD))
        self.assertEqual(user.profile.advocate, self.adv_b)
        self.assertEqual(user.profile.created_by, self.admin)
        self.assertEqual(get_user_role(user), "advocate")
        list_page = self.client.get(reverse("accounts:users"))
        self.assertNotContains(list_page, NEW_PASSWORD)

    def test_admin_creates_client_login(self):
        self.create("client", self.client_y, username="yasmin")
        self.assertEqual(
            get_user_model().objects.get(username="yasmin").profile.client, self.client_y
        )

    def test_record_that_already_has_login_cannot_be_reused(self):
        response = self.create("advocate", self.adv_a)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="newlogin").exists())

    def test_mismatched_or_weak_passwords_are_rejected(self):
        self.create("client", self.client_y, password2="Different-Pass-123")
        self.create("client", self.client_y, password1="123", password2="123")
        self.assertFalse(get_user_model().objects.filter(username="newlogin").exists())

    def test_duplicate_username_is_rejected_case_insensitively(self):
        response = self.create("client", self.client_y, username="AMNA")
        self.assertContains(response, "already taken")

    def test_unknown_role_is_404(self):
        self.assertEqual(
            self.client.get(reverse("accounts:user_create", args=["admin"])).status_code, 404
        )

    def test_deactivate_and_activate_account(self):
        url = reverse("accounts:user_toggle", args=[self.client_user.profile.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.client_user.refresh_from_db()
        self.assertFalse(self.client_user.is_active)
        self.client.logout()
        self.client.post(LOGIN, {"username": "xavier", "password": PASSWORD})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.client.force_login(self.admin)
        self.client.post(url)
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.is_active)

    def test_admin_resets_password(self):
        url = reverse("accounts:user_password", args=[self.advocate_user.profile.pk])
        self.assertContains(self.client.get(url), "Reset Password")
        response = self.client.post(
            url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
        )
        self.assertRedirects(response, reverse("accounts:users"))
        self.advocate_user.refresh_from_db()
        self.assertTrue(self.advocate_user.check_password(NEW_PASSWORD))

    def test_staff_accounts_cannot_be_managed_here(self):
        staff_profile = UserProfile.objects.create(
            user=get_user_model().objects.create_user("staff2", password=PASSWORD, is_staff=True),
            role=UserProfile.Role.ADVOCATE,
            advocate=Advocate.objects.create(name="Adv. Staff", phone="0300-4000001"),
        )
        for name in ("accounts:user_password", "accounts:user_toggle"):
            with self.subTest(name=name):
                response = self.client.post(reverse(name, args=[staff_profile.pk]))
                self.assertEqual(response.status_code, 404)

    def test_portal_users_cannot_manage_accounts(self):
        pk = self.client_user.profile.pk
        for user in (self.advocate_user, self.client_user):
            self.client.force_login(user)
            for url in (
                reverse("accounts:users"),
                reverse("accounts:user_create", args=["client"]),
                reverse("accounts:user_password", args=[pk]),
            ):
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(
                self.client.post(reverse("accounts:user_toggle", args=[pk])).status_code, 403
            )
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.is_active)
