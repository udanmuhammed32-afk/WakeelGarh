from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from activity.testing import make_case, make_staff
from courts.models import Court


class CourtModelTests(TestCase):
    def test_duplicate_name_is_rejected_case_insensitively(self):
        Court.objects.create(name="Civil Court Lahore", court_type="Civil Court", city="Lahore")
        court = Court(name="  civil   court lahore ", court_type="Civil Court", city="Lahore")
        with self.assertRaises(ValidationError):
            court.full_clean()

    def test_related_cases_match_court_name(self):
        court = Court.objects.create(
            name="Civil Court Lahore", court_type="Civil Court", city="Lahore"
        )
        case = make_case(court_name="civil court lahore")
        make_case("CV-502/2026", advocate=case.advocate, client=case.client, court_name="Other")
        self.assertEqual(list(court.related_cases()), [case])


class CourtViewTests(TestCase):
    def setUp(self):
        self.client.force_login(make_staff())
        self.court = Court.objects.create(
            name="District & Sessions Court Karachi",
            court_type=Court.CourtType.DISTRICT_SESSIONS,
            city="Karachi",
        )

    def test_list_search_and_filter(self):
        Court.objects.create(name="Family Court Lahore", court_type="Family Court", city="Lahore")
        response = self.client.get(reverse("courts:list"), {"q": "karachi"})
        self.assertContains(response, "District &amp; Sessions Court Karachi")
        self.assertNotContains(response, "Family Court Lahore")
        response = self.client.get(reverse("courts:list"), {"type": "Family Court"})
        self.assertContains(response, "Family Court Lahore")
        self.assertNotContains(response, "Sessions Court Karachi")

    def test_create_update_and_detail(self):
        response = self.client.post(
            reverse("courts:create"),
            {"name": "Banking Court Multan", "court_type": "Banking Court", "city": "Multan"},
        )
        self.assertRedirects(response, reverse("courts:list"))
        court = Court.objects.get(name="Banking Court Multan")
        response = self.client.post(
            reverse("courts:update", args=[court.pk]),
            {
                "name": "Banking Court Multan",
                "court_type": "Banking Court",
                "city": "Multan",
                "address": "Court Road",
            },
        )
        self.assertRedirects(response, reverse("courts:detail", args=[court.pk]))
        detail = self.client.get(reverse("courts:detail", args=[court.pk]))
        self.assertContains(detail, "Court Road")

    def test_case_form_suggests_directory_courts(self):
        response = self.client.get(reverse("cases:create"))
        self.assertContains(response, 'list="court-directory"')
        self.assertContains(response, '<option value="District &amp; Sessions Court Karachi">')

    def test_pages_require_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("courts:list")).status_code, 302)
