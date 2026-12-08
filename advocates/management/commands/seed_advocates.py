from django.core.management.base import BaseCommand

from advocates.models import Advocate

# Entirely fictional people. Emails use the reserved example.com domain and
# bar numbers use a made-up "DEMO" format.
SAMPLE_ADVOCATES = [
    {
        "name": "Adv. Sana Qureshi",
        "phone": "0300-9990001",
        "email": "sana.qureshi@example.com",
        "bar_registration_number": "DEMO-LHC-1001",
        "specialization": Advocate.Specialization.CRIMINAL,
        "address": "Chamber 14, Lahore High Court Bar, Lahore",
    },
    {
        "name": "Adv. Hamza Javed",
        "phone": "0321-9990002",
        "email": "hamza.javed@example.com",
        "bar_registration_number": "DEMO-SHC-1002",
        "specialization": Advocate.Specialization.CIVIL,
        "address": "Office 3, City Courts, Karachi",
    },
    {
        "name": "Adv. Maryam Sheikh",
        "phone": "0333-9990003",
        "email": "",
        "bar_registration_number": "DEMO-IHC-1003",
        "specialization": Advocate.Specialization.FAMILY,
        "address": "",
    },
    {
        "name": "Adv. Imran Butt",
        "phone": "0345-9990004",
        "email": "imran.butt@example.com",
        "bar_registration_number": "DEMO-LHC-1004",
        "specialization": Advocate.Specialization.CORPORATE,
        "address": "Suite 9, Mall Road, Lahore",
    },
]


class Command(BaseCommand):
    help = "Create a few fictional sample advocates. Safe to run more than once."

    def handle(self, *args, **options):
        created_count = 0
        for data in SAMPLE_ADVOCATES:
            defaults = {k: v for k, v in data.items() if k != "bar_registration_number"}
            _advocate, created = Advocate.objects.get_or_create(
                bar_registration_number=data["bar_registration_number"], defaults=defaults
            )
            created_count += created
        skipped = len(SAMPLE_ADVOCATES) - created_count
        self.stdout.write(
            self.style.SUCCESS(
                f"Sample advocates: {created_count} created, {skipped} already existed."
            )
        )
