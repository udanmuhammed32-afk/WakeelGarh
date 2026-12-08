from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection, models
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from advocates.models import Advocate
from dashboard import services

from .forms import ClientForm
from .models import Client

PASSWORD = "Str0ng-Test-Passw0rd!"

VALID_DATA = {
    "name": "Ahmed Raza",
    "phone": "0300-1234567",
    "email": "ahmed@example.com",
    "address": "House 1, Gulberg, Lahore",
}


def make_staff(username="staffuser"):
    return get_user_model().objects.create_user(username, password=PASSWORD, is_staff=True)


class ClientModelTests(TestCase):
    def test_create_client_and_str(self):
        client = Client.objects.create(**VALID_DATA)
        self.assertEqual(str(client), "Ahmed Raza")
        self.assertIsNotNone(client.created_at)
        self.assertIsNotNone(client.updated_at)
        self.assertEqual(client.get_absolute_url(), reverse("clients:detail", args=[client.pk]))

    def test_newest_clients_first(self):
        first = Client.objects.create(**VALID_DATA)
        second = Client.objects.create(**{**VALID_DATA, "name": "Second"})
        self.assertEqual(list(Client.objects.all()), [second, first])


class ClientFormTests(TestCase):
    def test_required_fields(self):
        form = ClientForm(data={})
        self.assertFalse(form.is_valid())
        for field in ["name", "phone", "address"]:
            self.assertIn(field, form.errors)
        self.assertNotIn("email", form.errors)  # email is optional

    def test_invalid_email(self):
        form = ClientForm(data={**VALID_DATA, "email": "not-an-email"})
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_invalid_phone(self):
        for bad in ["abc", "12", "0300-12a4567"]:
            form = ClientForm(data={**VALID_DATA, "phone": bad})
            self.assertFalse(form.is_valid(), bad)
            self.assertIn("phone", form.errors)

    def test_valid_phone_formats(self):
        for good in ["0300-1234567", "03001234567", "+92 300 1234567", "(042) 35761234"]:
            form = ClientForm(data={**VALID_DATA, "phone": good})
            self.assertTrue(form.is_valid(), form.errors)


class ClientViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = make_staff()
        cls.ahmed = Client.objects.create(**VALID_DATA)
        cls.fatima = Client.objects.create(
            name="Fatima Khan",
            phone="0321-7654321",
            email="fatima@law.example.com",
            address="Clifton, Karachi",
        )

    def setUp(self):
        self.client.force_login(self.staff)

    # --- access control ---------------------------------------------------
    def test_pages_require_login(self):
        self.client.logout()
        urls = [
            reverse("clients:list"),
            reverse("clients:create"),
            reverse("clients:detail", args=[self.ahmed.pk]),
            reverse("clients:update", args=[self.ahmed.pk]),
            reverse("clients:delete", args=[self.ahmed.pk]),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")

    def test_non_staff_forbidden(self):
        user = get_user_model().objects.create_user("plain", password=PASSWORD)
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("clients:list")).status_code, 403)

    # --- list and search --------------------------------------------------
    def test_list_page(self):
        response = self.client.get(reverse("clients:list"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "clients/client_list.html")
        self.assertContains(response, "Client Management")
        self.assertContains(response, "Ahmed Raza")
        self.assertContains(response, "Fatima Khan")
        self.assertEqual(list(response.context["clients"]), [self.fatima, self.ahmed])

    def test_list_empty_state(self):
        Client.objects.all().delete()
        response = self.client.get(reverse("clients:list"))
        self.assertContains(response, "No clients registered yet.")

    def search(self, query):
        response = self.client.get(reverse("clients:list"), {"q": query})
        return list(response.context["clients"])

    def test_search_by_name(self):
        self.assertEqual(self.search("fatima"), [self.fatima])

    def test_search_by_phone(self):
        self.assertEqual(self.search("1234567"), [self.ahmed])

    def test_search_by_email(self):
        self.assertEqual(self.search("law.example"), [self.fatima])

    def test_search_no_results(self):
        response = self.client.get(reverse("clients:list"), {"q": "zzz"})
        self.assertContains(response, "No clients match")

    def test_pagination_keeps_search(self):
        for i in range(12):
            Client.objects.create(name=f"Paged {i}", phone="0300-0000000", address="x")
        response = self.client.get(reverse("clients:list"), {"q": "Paged"})
        self.assertEqual(len(response.context["clients"]), 10)
        self.assertContains(response, "?page=2&amp;q=Paged")
        page2 = self.client.get(reverse("clients:list"), {"q": "Paged", "page": 2})
        self.assertEqual(len(page2.context["clients"]), 2)

    # --- detail -----------------------------------------------------------
    def test_detail_page(self):
        response = self.client.get(reverse("clients:detail", args=[self.ahmed.pk]))
        self.assertEqual(response.status_code, 200)
        for text in ["Ahmed Raza", "0300-1234567", "ahmed@example.com", "Gulberg"]:
            self.assertContains(response, text)
        self.assertContains(response, "Back to Clients")
        self.assertContains(response, "Edit Client")

    def test_nonexistent_client_returns_404(self):
        for name in ["detail", "update", "delete"]:
            response = self.client.get(reverse(f"clients:{name}", args=[99999]))
            self.assertEqual(response.status_code, 404)

    # --- create -----------------------------------------------------------
    def test_add_page_loads(self):
        response = self.client.get(reverse("clients:create"))
        self.assertContains(response, "Add New Client")
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_create_client(self):
        data = {**VALID_DATA, "name": "  Bilal   Hussain ", "phone": "0333-1112223"}
        response = self.client.post(reverse("clients:create"), data, follow=True)
        self.assertRedirects(response, reverse("clients:list"))
        client = Client.objects.get(phone="0333-1112223")
        self.assertEqual(client.name, "Bilal Hussain")
        self.assertContains(response, "was added successfully")

    def test_create_invalid_keeps_values_and_shows_errors(self):
        data = {**VALID_DATA, "name": "Kept Name", "email": "bad-email", "address": ""}
        response = self.client.post(reverse("clients:create"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Client.objects.count(), 2)
        self.assertContains(response, 'value="Kept Name"')
        self.assertContains(response, "Enter a valid email address.")
        self.assertContains(response, "This field is required.")
        self.assertContains(response, "is-invalid")

    # --- update -----------------------------------------------------------
    def test_update_client(self):
        url = reverse("clients:update", args=[self.ahmed.pk])
        response = self.client.get(url)
        self.assertContains(response, 'value="Ahmed Raza"')  # prepopulated
        data = {**VALID_DATA, "phone": "0300-7777777"}
        response = self.client.post(url, data, follow=True)
        self.assertRedirects(response, reverse("clients:detail", args=[self.ahmed.pk]))
        self.ahmed.refresh_from_db()
        self.assertEqual(self.ahmed.phone, "0300-7777777")
        self.assertContains(response, "was updated successfully")

    def test_update_invalid(self):
        url = reverse("clients:update", args=[self.ahmed.pk])
        response = self.client.post(url, {**VALID_DATA, "email": "nope"})
        self.assertEqual(response.status_code, 200)
        self.ahmed.refresh_from_db()
        self.assertEqual(self.ahmed.email, "ahmed@example.com")

    # --- delete -----------------------------------------------------------
    def test_delete_get_only_confirms(self):
        response = self.client.get(reverse("clients:delete", args=[self.ahmed.pk]))
        self.assertContains(response, "Are you sure")
        self.assertTrue(Client.objects.filter(pk=self.ahmed.pk).exists())

    def test_delete_client(self):
        response = self.client.post(reverse("clients:delete", args=[self.ahmed.pk]), follow=True)
        self.assertRedirects(response, reverse("clients:list"))
        self.assertFalse(Client.objects.filter(pk=self.ahmed.pk).exists())
        self.assertContains(response, "was deleted successfully")


class ReferencedClientDeletionTests(TransactionTestCase):
    """
    A client referenced by a case file must not be deleted.

    Member 3's CaseFile does not exist yet, so a temporary stand-in model with
    the agreed ForeignKey("clients.Client", on_delete=PROTECT) is registered
    for these tests only and removed afterwards.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        class CaseFileStandIn(models.Model):
            client = models.ForeignKey("clients.Client", on_delete=models.PROTECT)

            class Meta:
                app_label = "clients"
                db_table = "test_clients_casefile_standin"

        cls.CaseFile = CaseFileStandIn
        with connection.schema_editor() as editor:
            editor.create_model(CaseFileStandIn)

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as editor:
            editor.delete_model(cls.CaseFile)
        del apps.all_models["clients"]["casefilestandin"]
        apps.clear_cache()
        super().tearDownClass()

    def setUp(self):
        self.client.force_login(make_staff())

    def test_referenced_client_cannot_be_deleted(self):
        client = Client.objects.create(**VALID_DATA)
        self.CaseFile.objects.create(client=client)
        response = self.client.post(reverse("clients:delete", args=[client.pk]), follow=True)
        self.assertRedirects(response, reverse("clients:detail", args=[client.pk]))
        self.assertContains(response, "cannot be deleted because case files are linked")
        self.assertTrue(Client.objects.filter(pk=client.pk).exists())
        self.assertEqual(self.CaseFile.objects.count(), 1)

    def test_unreferenced_client_can_still_be_deleted(self):
        client = Client.objects.create(**VALID_DATA)
        self.client.post(reverse("clients:delete", args=[client.pk]))
        self.assertFalse(Client.objects.filter(pk=client.pk).exists())


class DashboardIntegrationTests(TestCase):
    """Member 2's models plug into Member 1's dashboard without changes."""

    def setUp(self):
        self.client.force_login(make_staff())

    def counts(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 200)
        cards = response.context["summary_cards"]
        return {card["key"]: (card["count"], card["integrated"]) for card in cards}

    def test_dashboard_finds_member_2_models(self):
        self.assertIs(services.get_module_model("clients"), Client)
        self.assertIs(services.get_module_model("advocates"), Advocate)

    def test_counts_follow_database(self):
        counts = self.counts()
        self.assertEqual(counts["clients"], (0, True))
        self.assertEqual(counts["advocates"], (0, True))

        self.client.post(reverse("clients:create"), VALID_DATA)
        self.client.post(reverse("clients:create"), {**VALID_DATA, "name": "Second"})
        self.client.post(
            reverse("advocates:create"), {"name": "Adv. Sana Qureshi", "phone": "0300-1112223"}
        )
        counts = self.counts()
        self.assertEqual(counts["clients"], (2, True))
        self.assertEqual(counts["advocates"], (1, True))

        self.client.post(reverse("clients:delete", args=[Client.objects.first().pk]))
        self.assertEqual(self.counts()["clients"], (1, True))

    def test_navbar_links_enabled(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertContains(response, f'href="{reverse("clients:list")}"')
        self.assertContains(response, f'href="{reverse("advocates:list")}"')
        self.assertNotContains(response, "Clients <small")
        self.assertNotContains(response, "Advocates <small")
