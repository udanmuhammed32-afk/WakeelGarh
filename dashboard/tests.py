import datetime
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import connection, models
from django.test import TestCase, TransactionTestCase
from django.test.utils import isolate_apps
from django.urls import reverse
from django.utils import timezone

from dashboard import services

PASSWORD = "Str0ng-Test-Passw0rd!"


def no_models(app_label, model_name):
    """Simulates a project where no team module has been integrated yet."""
    return None


class DashboardPendingIntegrationTests(TestCase):
    """Dashboard behaviour while Members 2-5 have not integrated their models."""

    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            "staffuser", password=PASSWORD, is_staff=True
        )

    def setUp(self):
        self.client.force_login(self.staff)
        patcher = mock.patch.object(services, "get_model_or_none", side_effect=no_models)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_dashboard_loads_for_staff(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard/index.html")
        self.assertContains(response, "Welcome to WakeelGarh")
        self.assertContains(response, "Legal Services Platform Overview")

    def test_dashboard_displays_four_summary_cards(self):
        response = self.client.get(reverse("dashboard:home"))
        cards = response.context["summary_cards"]
        self.assertEqual(
            [card["title"] for card in cards],
            ["Total Clients", "Total Advocates", "Total Cases", "Upcoming Hearings"],
        )
        self.assertContains(response, "lex-stat-card", count=4)

    def test_missing_models_show_zero_counts(self):
        response = self.client.get(reverse("dashboard:home"))
        for card in response.context["summary_cards"]:
            self.assertEqual(card["count"], 0)
            self.assertFalse(card["integrated"])
        self.assertEqual(
            response.context["module_status"],
            {"clients": False, "advocates": False, "cases": False, "hearings": False},
        )
        self.assertContains(response, "Pending integration", count=4)

    def test_missing_hearings_module_shows_pending_state(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertFalse(response.context["hearings_integrated"])
        self.assertEqual(response.context["upcoming_hearings"], [])
        self.assertContains(response, "Hearings module pending integration")


class ModelLookupTests(TestCase):
    def test_returns_none_for_missing_model(self):
        self.assertIsNone(services.get_model_or_none("clients", "ModelThatDoesNotExist"))
        self.assertIsNone(services.get_model_or_none("no_such_app", "Client"))

    def test_returns_installed_model(self):
        self.assertIs(services.get_model_or_none("auth", "User"), get_user_model())

    def test_contract_model_names(self):
        self.assertEqual(
            {key: value[:2] for key, value in services.MODULE_MODELS.items()},
            {
                "clients": ("clients", "Client"),
                "advocates": ("advocates", "Advocate"),
                "cases": ("cases", "CaseFile"),
                "hearings": ("hearings", "Hearing"),
            },
        )


class UnmigratedModelTests(TestCase):
    """A model that exists in code but whose table was never migrated."""

    @isolate_apps("dashboard")
    def test_unmigrated_model_counts_as_zero_and_pending(self):
        class Hearing(models.Model):
            hearing_date = models.DateField()
            start_time = models.TimeField()

            class Meta:
                app_label = "dashboard"
                db_table = "table_that_was_never_migrated"

        with mock.patch.object(services, "get_model_or_none", return_value=Hearing):
            with self.assertLogs("dashboard.services", level="WARNING"):
                cards = services.get_summary_cards()
                hearings, integrated = services.get_upcoming_hearings()
        self.assertTrue(all(card["count"] == 0 for card in cards))
        self.assertFalse(any(card["integrated"] for card in cards))
        self.assertEqual((hearings, integrated), ([], False))
        # The test transaction must still be usable afterwards.
        self.assertEqual(get_user_model().objects.count(), 0)


@isolate_apps("dashboard")
def build_contract_models():
    """
    Minimal stand-ins that follow docs/integration-contract.md. They live in an
    isolated registry, so they never clash with the real models of Members 2-5.
    """

    class Client(models.Model):
        name = models.CharField(max_length=100)

        class Meta:
            app_label = "dashboard"
            db_table = "test_contract_client"

    class Advocate(models.Model):
        name = models.CharField(max_length=100)

        class Meta:
            app_label = "dashboard"
            db_table = "test_contract_advocate"

    class CaseFile(models.Model):
        case_number = models.CharField(max_length=50)
        title = models.CharField(max_length=200)
        client = models.ForeignKey(Client, on_delete=models.CASCADE)
        advocate = models.ForeignKey(Advocate, on_delete=models.PROTECT)

        class Meta:
            app_label = "dashboard"
            db_table = "test_contract_casefile"

    class Hearing(models.Model):
        case = models.ForeignKey(CaseFile, on_delete=models.CASCADE)
        advocate = models.ForeignKey(Advocate, on_delete=models.PROTECT)
        hearing_date = models.DateField()
        start_time = models.TimeField()
        end_time = models.TimeField()
        courtroom = models.CharField(max_length=150, blank=True)

        class Meta:
            app_label = "dashboard"
            db_table = "test_contract_hearing"

    return {
        ("clients", "Client"): Client,
        ("advocates", "Advocate"): Advocate,
        ("cases", "CaseFile"): CaseFile,
        ("hearings", "Hearing"): Hearing,
    }


class DashboardIntegratedModelsTests(TransactionTestCase):
    """Dashboard reads real database rows once compatible models exist."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.contract_models = build_contract_models()
        with connection.schema_editor() as editor:
            for model in cls.contract_models.values():
                editor.create_model(model)

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as editor:
            for model in reversed(list(cls.contract_models.values())):
                editor.delete_model(model)
        super().tearDownClass()

    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            "staffuser", password=PASSWORD, is_staff=True
        )
        self.client.force_login(self.staff)
        patcher = mock.patch.object(
            services,
            "get_model_or_none",
            side_effect=lambda app, name: self.contract_models.get((app, name)),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        m = self.contract_models
        self.Client = m[("clients", "Client")]
        self.Advocate = m[("advocates", "Advocate")]
        self.CaseFile = m[("cases", "CaseFile")]
        self.Hearing = m[("hearings", "Hearing")]

        # These tables are not flushed automatically between tests, so clear them.
        for model in (self.Hearing, self.CaseFile, self.Advocate, self.Client):
            model.objects.all().delete()

    def test_counts_and_upcoming_hearings_come_from_database(self):
        today = timezone.localdate()
        client_a = self.Client.objects.create(name="Ali Raza")
        self.Client.objects.create(name="Sana Khan")
        advocate = self.Advocate.objects.create(name="Adv. Ayesha Malik")
        case = self.CaseFile.objects.create(
            case_number="CR-101/2026", title="State vs Raza", client=client_a, advocate=advocate
        )

        def hearing(days, hour, court="Sessions Court Lahore"):
            return self.Hearing.objects.create(
                case=case,
                advocate=advocate,
                hearing_date=today + datetime.timedelta(days=days),
                start_time=datetime.time(hour, 0),
                end_time=datetime.time(hour, 45),
                courtroom=court,
            )

        past = hearing(-1, 9, court="Old Court")
        later = hearing(5, 9)
        today_late = hearing(0, 14)
        today_early = hearing(0, 10)

        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 200)

        counts = {card["key"]: card["count"] for card in response.context["summary_cards"]}
        self.assertEqual(counts, {"clients": 2, "advocates": 1, "cases": 1, "hearings": 3})
        self.assertTrue(all(response.context["module_status"].values()))

        # Only today/future hearings, ordered by date then time.
        self.assertTrue(response.context["hearings_integrated"])
        self.assertEqual(
            [h.pk for h in response.context["upcoming_hearings"]],
            [today_early.pk, today_late.pk, later.pk],
        )
        self.assertNotIn(past.pk, [h.pk for h in response.context["upcoming_hearings"]])
        self.assertContains(response, "CR-101/2026")
        self.assertContains(response, "State vs Raza")
        self.assertContains(response, "Adv. Ayesha Malik")
        self.assertNotContains(response, "Old Court")
        self.assertNotContains(response, "Pending integration")

    def test_counts_update_when_records_change(self):
        c = self.Client.objects.create(name="Temp Client")
        self.assertEqual(services.get_summary_cards()[0]["count"], 1)
        c.delete()
        self.assertEqual(services.get_summary_cards()[0]["count"], 0)

    def test_empty_upcoming_hearings_list(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertTrue(response.context["hearings_integrated"])
        self.assertEqual(response.context["upcoming_hearings"], [])
        self.assertContains(response, "No upcoming hearings.")
