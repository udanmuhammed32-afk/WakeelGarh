"""Shared role fixtures for the multi-role tests (fictional data only)."""

import datetime

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from accounts.models import UserProfile
from activity.testing import PASSWORD, make_case, make_staff
from advocates.models import Advocate
from clients.models import Client
from documents.models import Document
from hearings.models import Hearing

TODAY = timezone.localdate()


def make_login(username, role, record, **extra):
    user = get_user_model().objects.create_user(username, password=PASSWORD, **extra)
    link = {"advocate": record} if role == UserProfile.Role.ADVOCATE else {"client": record}
    UserProfile.objects.create(user=user, role=role, **link)
    return user


def make_hearing(case, days, **extra):
    return Hearing.objects.create(
        case=case,
        advocate=case.advocate,
        hearing_date=TODAY + datetime.timedelta(days=days),
        start_time=datetime.time(10),
        end_time=datetime.time(11),
        **extra,
    )


def make_document(case, title, shared=False):
    upload = SimpleUploadedFile("file.pdf", b"%PDF-1.4 fictional", content_type="application/pdf")
    return Document.objects.create(
        case=case, title=title, category="Petition", file=upload, shared_with_client=shared
    )


class RoleFixtures:
    """Two advocates, two clients, one case each; a login for advocate A and client X."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = make_staff("chamber_admin")
        cls.adv_a = Advocate.objects.create(name="Adv. Amna Fictional", phone="0300-1000001")
        cls.adv_b = Advocate.objects.create(name="Adv. Bilal Fictional", phone="0300-1000002")
        cls.client_x = Client.objects.create(
            name="Xavier Sample", phone="0300-2000001", address="1 Sample Road, Lahore"
        )
        cls.client_y = Client.objects.create(
            name="Yasmin Sample", phone="0300-2000002", address="2 Sample Road, Lahore"
        )
        cls.case_a = make_case(
            "CV-A/2026", advocate=cls.adv_a, client=cls.client_x, description="SECRET-STRATEGY"
        )
        cls.case_b = make_case("CV-B/2026", advocate=cls.adv_b, client=cls.client_y)
        cls.advocate_user = make_login("amna", UserProfile.Role.ADVOCATE, cls.adv_a)
        cls.client_user = make_login("xavier", UserProfile.Role.CLIENT, cls.client_x)
