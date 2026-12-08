"""
Object-oriented case-type classes (the OOP part of Member 3).

The database keeps ONE table of cases (the CaseFile model). These plain Python
classes wrap a CaseFile record and add behaviour that depends on its type:

    BaseCase            common behaviour (used directly for Family cases)
     ├── CriminalCase   criminal-specific behaviour
     └── CivilCase      civil-specific behaviour

OOP concepts shown here:
- Inheritance:   CriminalCase and CivilCase extend BaseCase and reuse its code.
- Polymorphism:  get_case_requirements() / get_case_summary() are called the same
                 way on every object, but the result depends on the case type.
- Encapsulation: the wrapped record is stored in a "private" attribute
                 (self._case_file) and only exposed read-only.

The checklists are general reference information for chamber staff, not legal advice.
"""


class BaseCase:
    """Behaviour shared by every case. Family cases use this class as-is."""

    case_type = None  # subclasses set this to a CaseFile.CaseType value
    client_role = "Client"
    opposing_role = "Opposing Party"

    COMMON_REQUIREMENTS = (
        "Signed Vakalatnama (power of attorney) from the client",
        "Copy of the client's CNIC",
        "Court fee / stamp paper as applicable",
    )

    def __init__(self, case_file):
        self._case_file = case_file  # encapsulated: read through the property below

    @property
    def case_file(self):
        return self._case_file

    # --- methods subclasses customise (polymorphism) ----------------------
    def get_specific_requirements(self):
        """Documents needed only for this type of case. Overridden by subclasses."""
        return []

    def get_nature_description(self):
        return f"{self._case_file.get_case_type_display()} matter"

    # --- methods every case inherits --------------------------------------
    def get_case_requirements(self):
        """Common documents followed by the type-specific ones."""
        return list(self.COMMON_REQUIREMENTS) + list(self.get_specific_requirements())

    def get_case_summary(self):
        case = self._case_file
        return (
            f"{case.case_number}: {self.get_nature_description()} before "
            f"{case.court_name}. {self.client_role}: {case.client}. "
            f"Advocate: {case.advocate}. Status: {case.get_status_display()}."
        )


class CriminalCase(BaseCase):
    case_type = "Criminal"
    client_role = "Complainant / Accused"
    opposing_role = "The State / Prosecution"

    def get_specific_requirements(self):
        return [
            "Copy of the FIR (First Information Report)",
            "Police report / challan (Section 173 CrPC), once submitted",
            "Bail application and surety documents, if the accused is in custody",
        ]

    def get_nature_description(self):
        return "Criminal prosecution"


class CivilCase(BaseCase):
    case_type = "Civil"
    client_role = "Plaintiff / Defendant"
    opposing_role = "Other Party"

    def get_specific_requirements(self):
        return [
            "Plaint or written statement",
            "Supporting documentary evidence (agreements, title documents, receipts)",
            "List of witnesses",
        ]

    def get_nature_description(self):
        return "Civil suit"


def build_case(case_file):
    """
    Factory: return the right case object for a CaseFile record.

    Finds the BaseCase subclass whose `case_type` matches; any other type
    (e.g. Family) uses BaseCase itself.
    """
    for case_class in BaseCase.__subclasses__():
        if case_class.case_type == case_file.case_type:
            return case_class(case_file)
    return BaseCase(case_file)
