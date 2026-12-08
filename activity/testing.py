"""Small fixtures shared by the feature-upgrade tests (fictional data only)."""

import datetime

from django.contrib.auth import get_user_model
from django.utils import timezone

from advocates.models import Advocate
from cases.models import CaseFile
from clients.models import Client

PASSWORD = "Str0ng-Test-Passw0rd!"


def make_staff(username="staffer", **extra):
    return get_user_model().objects.create_user(username, password=PASSWORD, is_staff=True, **extra)


def make_case(number="CV-501/2026", advocate=None, client=None, **extra):
    client = client or Client.objects.create(
        name="Fictional Client", phone="0300-1112223", address="12 Test Road, Lahore"
    )
    advocate = advocate or Advocate.objects.create(name="Adv. Fictional", phone="0321-1234567")
    defaults = {
        "title": "Fictional Client vs Sample Co.",
        "case_type": CaseFile.CaseType.CIVIL,
        "court_name": "Civil Court Lahore",
        "filing_date": timezone.localdate() - datetime.timedelta(days=30),
    }
    defaults.update(extra)
    return CaseFile.objects.create(case_number=number, client=client, advocate=advocate, **defaults)
