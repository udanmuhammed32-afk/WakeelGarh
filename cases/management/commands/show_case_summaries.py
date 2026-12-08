from django.core.management.base import BaseCommand

from cases.models import CaseFile


class Command(BaseCommand):
    """Prints every case through its OOP case object (polymorphism demo)."""

    help = "Show the type-specific summary and document checklist of each case."

    def handle(self, *args, **options):
        cases = CaseFile.objects.select_related("client", "advocate")
        if not cases:
            self.stdout.write("No cases found. Run `seed_cases` first.")
            return
        for case in cases:
            case_object = case.as_case_object()  # CriminalCase, CivilCase or BaseCase
            self.stdout.write(self.style.MIGRATE_HEADING(type(case_object).__name__))
            # Same method calls for every object; the output depends on the class.
            self.stdout.write(f"  {case_object.get_case_summary()}")
            for item in case_object.get_case_requirements():
                self.stdout.write(f"   - {item}")
