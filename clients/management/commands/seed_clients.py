from django.core.management.base import BaseCommand

from clients.models import Client

# Entirely fictional people. Emails use the reserved example.com domain.
SAMPLE_CLIENTS = [
    {
        "name": "Ahmed Raza Siddiqui",
        "phone": "0300-1110001",
        "email": "ahmed.siddiqui@example.com",
        "address": "House 12, Street 4, Gulberg III, Lahore",
    },
    {
        "name": "Fatima Noor Khan",
        "phone": "0321-2220002",
        "email": "fatima.khan@example.com",
        "address": "Flat 7-B, Clifton Block 5, Karachi",
    },
    {
        "name": "Bilal Hussain Qureshi",
        "phone": "0333-3330003",
        "email": "",
        "address": "Plot 45, Sector G-11/2, Islamabad",
    },
    {
        "name": "Ayesha Tariq Malik",
        "phone": "0345-4440004",
        "email": "ayesha.malik@example.com",
        "address": "Mohallah Shah Faisal, Satellite Town, Rawalpindi",
    },
    {
        "name": "Usman Ghani Traders",
        "phone": "(042) 35550005",
        "email": "accounts@usmanghanitraders.example.com",
        "address": "Shop 18, Hall Road, Lahore",
    },
]


class Command(BaseCommand):
    help = "Create a few fictional sample clients. Safe to run more than once."

    def handle(self, *args, **options):
        created_count = 0
        for data in SAMPLE_CLIENTS:
            _client, created = Client.objects.get_or_create(
                name=data["name"],
                phone=data["phone"],
                defaults={"email": data["email"], "address": data["address"]},
            )
            created_count += created
        skipped = len(SAMPLE_CLIENTS) - created_count
        self.stdout.write(
            self.style.SUCCESS(
                f"Sample clients: {created_count} created, {skipped} already existed."
            )
        )
