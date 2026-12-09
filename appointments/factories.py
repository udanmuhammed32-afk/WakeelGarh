"""Small helpers that build fictional users, clients and lawyers for tests.

All names and numbers here are invented sample data, used only in tests.
"""

import datetime
import itertools

from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import UserProfile
from advocates.models import Advocate
from clients.models import Client
from lawyers.models import WeeklySchedule

PASSWORD = "Sample-Pass-For-Tests-91"
_seq = itertools.count(1)


def make_admin(username="superadmin"):
    return get_user_model().objects.create_user(
        username=username, password=PASSWORD, is_staff=True, is_superuser=True
    )


def make_client(name="Sample Client", username=None):
    n = next(_seq)
    username = username or f"client{n}"
    user = get_user_model().objects.create_user(
        username=username, password=PASSWORD, email=f"{username}@example.test"
    )
    client = Client.objects.create(
        name=name,
        phone="0300-1234567",
        email=user.email,
        address="House 1, Sample Street",
        city="Lahore",
    )
    UserProfile.objects.create(user=user, role=UserProfile.Role.CLIENT, client=client)
    return user, client


def make_lawyer(
    name="Adv. Sample Lawyer",
    username=None,
    verified=True,
    hours=(datetime.time(9, 0), datetime.time(17, 0)),
    break_time=None,
    specialization=Advocate.Specialization.CIVIL,
    city="Lahore",
):
    """A lawyer who works every day `hours` (so any future date is a working day)."""
    n = next(_seq)
    username = username or f"lawyer{n}"
    user = get_user_model().objects.create_user(
        username=username, password=PASSWORD, email=f"{username}@example.test"
    )
    advocate = Advocate.objects.create(
        name=name,
        phone="0301-7654321",
        email=user.email,
        bar_registration_number=f"TEST-BAR-{n:04d}",
        specialization=specialization,
        address="Office 2, Sample Chambers",
        city=city,
        experience_years=8,
        bio="Fictional lawyer used in automated tests.",
        verification_status=(
            Advocate.Verification.VERIFIED if verified else Advocate.Verification.PENDING
        ),
        verified_at=timezone.now() if verified else None,
        appointment_minutes=60,
    )
    UserProfile.objects.create(user=user, role=UserProfile.Role.ADVOCATE, advocate=advocate)
    for weekday in range(7):
        WeeklySchedule.objects.create(
            advocate=advocate,
            weekday=weekday,
            start_time=hours[0],
            end_time=hours[1],
            break_start=break_time[0] if break_time else None,
            break_end=break_time[1] if break_time else None,
        )
    return user, advocate


def future_day(days=3):
    return timezone.localdate() + datetime.timedelta(days=days)


def t(hour, minute=0):
    return datetime.time(hour, minute)
