import datetime

from django.core.management.base import BaseCommand

from advocates.models import Advocate
from cases.models import CaseFile
from clients.models import Client

# Entirely fictional cases. Case numbers use a "DEMO-" prefix so they are easy to spot.
# client / advocate name the records created by seed_clients and seed_advocates.
SAMPLE_CASES = [
    {
        "case_number": "DEMO-CR-101/2026",
        "title": "State vs Bilal Hussain Qureshi (fictional)",
        "client": "Bilal Hussain Qureshi",
        "advocate": "Adv. Sana Qureshi",
        "case_type": CaseFile.CaseType.CRIMINAL,
        "court_name": "Court of Sessions, Islamabad",
        "filing_date": datetime.date(2026, 3, 14),
        "status": CaseFile.Status.HEARING,
        "description": "Demonstration criminal case for the LexChamber project.",
    },
    {
        "case_number": "DEMO-CV-202/2026",
        "title": "Ahmed Raza Siddiqui vs Fictional Builders Ltd.",
        "client": "Ahmed Raza Siddiqui",
        "advocate": "Adv. Hamza Javed",
        "case_type": CaseFile.CaseType.CIVIL,
        "court_name": "Civil Court, Lahore",
        "filing_date": datetime.date(2026, 5, 2),
        "status": CaseFile.Status.FILED,
        "description": "Demonstration civil recovery suit.",
    },
    {
        "case_number": "DEMO-FM-303/2026",
        "title": "In re Guardianship — Fatima Noor Khan (fictional)",
        "client": "Fatima Noor Khan",
        "advocate": "Adv. Maryam Sheikh",
        "case_type": CaseFile.CaseType.FAMILY,
        "court_name": "Family Court, Karachi",
        "filing_date": datetime.date(2026, 7, 20),
        "status": CaseFile.Status.ADJOURNED,
        "description": "",
    },
    {
        "case_number": "DEMO-CV-404/2025",
        "title": "Usman Ghani Traders vs Fictional Supplies Co.",
        "client": "Usman Ghani Traders",
        "advocate": "Adv. Imran Butt",
        "case_type": CaseFile.CaseType.CIVIL,
        "court_name": "Civil Court, Lahore",
        "filing_date": datetime.date(2025, 11, 5),
        "status": CaseFile.Status.DECIDED,
        "description": "Demonstration commercial dispute.",
    },
]


class Command(BaseCommand):
    help = (
        "Create a few fictional sample cases using existing clients and advocates. "
        "Safe to run more than once; existing cases are never changed."
    )

    def handle(self, *args, **options):
        if not Client.objects.exists() or not Advocate.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    "No clients or advocates found. Run `seed_clients` and "
                    "`seed_advocates` first (or add them through the website)."
                )
            )
            return

        created_count = 0
        for data in SAMPLE_CASES:
            data = dict(data)
            # Prefer the matching sample record; otherwise fall back to any existing one.
            client = (
                Client.objects.filter(name=data.pop("client")).first() or Client.objects.first()
            )
            advocate = (
                Advocate.objects.filter(name=data.pop("advocate")).first()
                or Advocate.objects.first()
            )
            _case, created = CaseFile.objects.get_or_create(
                case_number=data.pop("case_number"),
                defaults={**data, "client": client, "advocate": advocate},
            )
            created_count += created

        skipped = len(SAMPLE_CASES) - created_count
        self.stdout.write(
            self.style.SUCCESS(f"Sample cases: {created_count} created, {skipped} already existed.")
        )
