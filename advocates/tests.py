from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .forms import AdvocateForm
from .models import Advocate

PASSWORD = "Str0ng-Test-Passw0rd!"

VALID_DATA = {
    "name": "Adv. Sana Qureshi",
    "phone": "0300-1234567",
    "email": "sana@example.com",
    "bar_registration_number": "LHC-1001",
    "specialization": Advocate.Specialization.CRIMINAL,
    "address": "Chamber 14, Lahore",
}


class AdvocateModelTests(TestCase):
    def test_create_advocate_and_str(self):
        advocate = Advocate.objects.create(**VALID_DATA)
        self.assertEqual(str(advocate), "Adv. Sana Qureshi")
        self.assertIsNotNone(advocate.created_at)

    def test_database_rejects_duplicate_bar_number(self):
        Advocate.objects.create(**VALID_DATA)
        with self.assertRaises(IntegrityError):
            Advocate.objects.create(**{**VALID_DATA, "name": "Other"})

    def test_many_advocates_may_leave_bar_number_blank(self):
        Advocate.objects.create(name="A", phone="0300-1111111")
        Advocate.objects.create(name="B", phone="0300-2222222")
        self.assertEqual(Advocate.objects.filter(bar_registration_number="").count(), 2)


class AdvocateFormTests(TestCase):
    def test_required_fields(self):
        form = AdvocateForm(data={})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"name", "phone"})

    def test_only_name_and_phone_needed(self):
        form = AdvocateForm(data={"name": "Adv. X", "phone": "0300-1234567"})
        self.assertTrue(form.is_valid(), form.errors)

    def test_invalid_email(self):
        form = AdvocateForm(data={**VALID_DATA, "email": "bad@"})
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_invalid_phone(self):
        form = AdvocateForm(data={**VALID_DATA, "phone": "phone-number"})
        self.assertFalse(form.is_valid())
        self.assertIn("phone", form.errors)

    def test_duplicate_bar_registration_number(self):
        Advocate.objects.create(**VALID_DATA)
        form = AdvocateForm(data={**VALID_DATA, "bar_registration_number": " lhc-1001 "})
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors["bar_registration_number"],
            ["An advocate with this bar registration number already exists."],
        )
        self.assertEqual(form.non_field_errors(), [])

    def test_bar_number_is_normalised(self):
        form = AdvocateForm(data={**VALID_DATA, "bar_registration_number": "  lhc-2002 "})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["bar_registration_number"], "LHC-2002")


class AdvocateViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            "staffuser", password=PASSWORD, is_staff=True
        )
        cls.sana = Advocate.objects.create(**VALID_DATA)
        cls.hamza = Advocate.objects.create(
            name="Adv. Hamza Javed",
            phone="0321-7654321",
            email="hamza@example.com",
            specialization=Advocate.Specialization.FAMILY,
        )

    def setUp(self):
        self.client.force_login(self.staff)

    def test_pages_require_login(self):
        self.client.logout()
        for url in [
            reverse("advocates:list"),
            reverse("advocates:create"),
            reverse("advocates:detail", args=[self.sana.pk]),
        ]:
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")

    def test_list_page(self):
        response = self.client.get(reverse("advocates:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Advocate Management")
        self.assertContains(response, "Adv. Sana Qureshi")
        self.assertContains(response, "LHC-1001")
        self.assertEqual(list(response.context["advocates"]), [self.hamza, self.sana])

    def test_list_empty_state(self):
        Advocate.objects.all().delete()
        response = self.client.get(reverse("advocates:list"))
        self.assertContains(response, "No advocates registered yet.")

    def search(self, query):
        response = self.client.get(reverse("advocates:list"), {"q": query})
        return list(response.context["advocates"])

    def test_search_by_name(self):
        self.assertEqual(self.search("hamza"), [self.hamza])

    def test_search_by_specialization(self):
        self.assertEqual(self.search("criminal"), [self.sana])
        self.assertEqual(self.search("Family Law"), [self.hamza])

    def test_search_by_phone_and_email(self):
        self.assertEqual(self.search("7654321"), [self.hamza])
        self.assertEqual(self.search("sana@"), [self.sana])

    def test_detail_page(self):
        response = self.client.get(reverse("advocates:detail", args=[self.sana.pk]))
        self.assertEqual(response.status_code, 200)
        for text in [
            "Adv. Sana Qureshi",
            "LHC-1001",
            "Criminal Law",
            "Chamber 14",
            "Back to Advocates",
        ]:
            self.assertContains(response, text)

    def test_nonexistent_advocate_returns_404(self):
        response = self.client.get(reverse("advocates:detail", args=[99999]))
        self.assertEqual(response.status_code, 404)

    def test_add_page_loads(self):
        response = self.client.get(reverse("advocates:create"))
        self.assertContains(response, "Add New Advocate")
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_create_advocate(self):
        data = {
            "name": "Adv. Maryam Sheikh",
            "phone": "0333-1112223",
            "email": "",
            "bar_registration_number": "ihc-3003",
            "specialization": Advocate.Specialization.CIVIL,
            "address": "",
        }
        response = self.client.post(reverse("advocates:create"), data, follow=True)
        self.assertRedirects(response, reverse("advocates:list"))
        advocate = Advocate.objects.get(name="Adv. Maryam Sheikh")
        self.assertEqual(advocate.bar_registration_number, "IHC-3003")
        self.assertContains(response, "was added successfully")

    def test_create_duplicate_bar_number_shows_error(self):
        data = {**VALID_DATA, "name": "Someone Else", "phone": "0300-9999999"}
        response = self.client.post(reverse("advocates:create"), data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertContains(response, 'value="Someone Else"')  # input preserved
        self.assertEqual(Advocate.objects.count(), 2)

    def test_no_edit_or_delete_urls(self):
        # Member 2's scope for advocates is add + view only.
        response = self.client.get(f"/advocates/{self.sana.pk}/delete/")
        self.assertEqual(response.status_code, 404)
        response = self.client.post(f"/advocates/{self.sana.pk}/delete/")
        self.assertTrue(Advocate.objects.filter(pk=self.sana.pk).exists())
