"""
Load a small, verified set of Pakistani legal acts and sections.

Every heading below was copied from, and every summary paraphrased from, the
official consolidated text published on the Pakistan Code website (Ministry of
Law and Justice), downloaded on the date in VERIFIED_ON. Summaries are
simplified and may omit provisos, explanations and amendments.

Safe to run repeatedly: existing acts/sections (including ones edited by users)
are never overwritten, and no section is linked to any case.
"""

import datetime

from django.core.management.base import BaseCommand
from django.db import transaction

from legal_sections.models import LegalAct, LegalSection

VERIFIED_ON = datetime.date(2026, 12, 9)
PDF = "https://pakistancode.gov.pk/pdffiles/administrator{}.pdf"

ACTS = [
    {
        "short_name": "PPC",
        "name": "Pakistan Penal Code, 1860",
        "year": 1860,
        "description": "Act XLV of 1860. Defines criminal offences and their punishments.",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5lo-sg-jjjjjjjjjjjjj",
        "pdf": PDF.format("acbdabf2b79c8956d6ea4804fcceb92d"),
        "sections": [
            (
                "34",
                "Acts done by several persons in furtherance of common intention",
                "When a criminal act is done by several persons in furtherance of the common "
                "intention of all, each of them is liable for that act as if he had done it alone.",
                "common intention, joint liability, several persons",
            ),
            (
                "302",
                "Punishment of qatl-e-amd",
                "Sets out the punishment for qatl-e-amd (intentional killing), subject to the "
                "provisions of the Chapter: death as qisas; death or imprisonment for life as "
                "ta'zir where the proof required for qisas is not available; or imprisonment in "
                "the other circumstances described in the section.",
                "murder, qatl-e-amd, qatl-i-amd, qisas, tazir, homicide",
            ),
            (
                "379",
                "Punishment for theft",
                "Whoever commits theft is punishable with imprisonment of either description "
                "for up to three years, or with fine, or with both.",
                "theft, stealing, property",
            ),
            (
                "420",
                "Cheating and dishonestly inducing delivery of property",
                "Whoever cheats and thereby dishonestly induces the person deceived to deliver "
                "property, or to make, alter or destroy a valuable security, is punishable with "
                "imprisonment of either description for up to seven years and is also liable "
                "to fine.",
                "cheating, fraud, deception, valuable security",
            ),
            (
                "489-F",
                "Dishonestly issuing a cheque",
                "Whoever dishonestly issues a cheque towards repayment of a loan or fulfilment of "
                "an obligation, which is dishonoured on presentation, is punishable with "
                "imprisonment up to three years, or fine, or both, unless he proves he had "
                "arranged with his bank for the cheque to be honoured and the bank was at fault.",
                "cheque, dishonoured cheque, bounced cheque, 489F, bank",
            ),
        ],
    },
    {
        "short_name": "CrPC",
        "name": "Code of Criminal Procedure, 1898",
        "year": 1898,
        "description": "Act V of 1898. Procedure for investigation, inquiry and trial of offences.",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apaUY2Npa5lp-sg-jjjjjjjjjjjjj",
        "pdf": PDF.format("7db1e56f0f1d39a6e67573ec6b0944e2"),
        "sections": [
            (
                "154",
                "Information in cognizable cases",
                "Information about a cognizable offence given to the officer in charge of a "
                "police station must be reduced to writing (if oral), read over to the informant, "
                "signed by the informant, and its substance entered in the prescribed book.",
                "FIR, first information report, police, cognizable offence",
            ),
            (
                "173",
                "Report of police-officer",
                "Every investigation must be completed without unnecessary delay, and the officer "
                "in charge of the police station must then forward a report, through the Public "
                "Prosecutor, to the Magistrate empowered to take cognizance of the offence.",
                "challan, police report, investigation, final report",
            ),
            (
                "497",
                "When bail may be taken in case of non-bailable offence",
                "A person accused of a non-bailable offence who is arrested, detained or brought "
                "before a Court may be released on bail, but not where there are reasonable "
                "grounds to believe he is guilty of the serious offences described in the section.",
                "bail, non-bailable offence, release",
            ),
            (
                "498",
                "Power to direct admission to bail or reduction of bail",
                "The amount of a bail bond must suit the circumstances and not be excessive; the "
                "High Court or Court of Session may direct that a person be admitted to bail or "
                "that the bail required be reduced.",
                "bail, pre-arrest bail, reduction of bail, High Court, Sessions Court",
            ),
        ],
    },
    {
        "short_name": "CPC",
        "name": "Code of Civil Procedure, 1908",
        "year": 1908,
        "description": "Act V of 1908. Procedure of the civil courts.",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-apeb-sg-jjjjjjjjjjjjj",
        "pdf": PDF.format("6598dabbad120033d4d42d717dcf9755"),
        "sections": [
            (
                "9",
                "Courts to try all civil suits unless barred",
                "Civil courts have jurisdiction to try all suits of a civil nature, except suits "
                "whose cognizance is expressly or impliedly barred.",
                "jurisdiction, civil suit",
            ),
            (
                "10",
                "Stay of suit",
                "A court must not proceed with the trial of a suit where the matter in issue is "
                "also directly and substantially in issue in an earlier suit between the same "
                "parties that is pending in a competent court in Pakistan.",
                "stay, pending suit, sub judice",
            ),
            (
                "11",
                "Res Judicata",
                "A court must not try a suit or issue that was directly and substantially in "
                "issue in a former suit between the same parties, litigating under the same "
                "title, and was heard and finally decided by a competent court.",
                "res judicata, former suit, finality",
            ),
            (
                "151",
                "Saving of inherent powers of Court",
                "Nothing in the Code limits the inherent power of the Court, to be exercised after "
                "recording reasons, to make orders necessary for the ends of justice or to "
                "prevent abuse of the process of the Court.",
                "inherent powers, ends of justice, abuse of process",
            ),
        ],
    },
    {
        "short_name": "Contract Act",
        "name": "Contract Act, 1872",
        "year": 1872,
        "description": "Act IX of 1872. Defines and amends the law relating to contracts.",
        "source_url": "https://pakistancode.gov.pk/english/UY2FqaJw1-apaUY2Fqa-a50=-sg-jjjjjjjjjjjjj",
        "pdf": PDF.format("8332a6df32386960ac7d81a5cf7aade2"),
        "sections": [
            (
                "2",
                "Interpretation clause",
                "Defines key terms used in the Act, such as proposal, acceptance, promise, "
                "promisor, promisee and consideration.",
                "definitions, proposal, acceptance, promise, consideration",
            ),
            (
                "10",
                "What agreements are contracts",
                "Agreements are contracts if made by the free consent of parties competent to "
                "contract, for a lawful consideration and with a lawful object, and not expressly "
                "declared void.",
                "valid contract, free consent, lawful consideration, agreement",
            ),
            (
                "25",
                "Agreement without consideration void, unless it is in writing and registered, "
                "or is a promise to compensate for something done, or is a promise to pay a debt "
                "barred by limitation law",
                "An agreement made without consideration is void, except in the cases listed in "
                "the section (as its heading describes).",
                "consideration, void agreement, time-barred debt",
            ),
            (
                "73",
                "Compensation for loss or damage caused by breach of contract",
                "When a contract is broken, the party who suffers is entitled to compensation for "
                "loss or damage that naturally arose from the breach, or that the parties knew "
                "was likely to result from it.",
                "breach of contract, damages, compensation",
            ),
            (
                "74",
                "Compensation for breach of contract where penalty stipulated for",
                "Where a contract names a sum or a penalty payable on breach, the injured party "
                "may receive reasonable compensation not exceeding that amount, whether or not "
                "actual loss is proved.",
                "penalty clause, liquidated damages, breach of contract",
            ),
        ],
    },
]


class Command(BaseCommand):
    help = "Load verified Pakistani legal acts and sections (safe to run more than once)."

    @transaction.atomic
    def handle(self, *args, **options):
        acts_created = sections_created = sections_existing = 0
        for act_data in ACTS:
            act = LegalAct.objects.filter(short_name__iexact=act_data["short_name"]).first()
            if act is None:
                act = LegalAct.objects.create(
                    short_name=act_data["short_name"],
                    name=act_data["name"],
                    year=act_data["year"],
                    description=act_data["description"],
                    source_url=act_data["source_url"],
                )
                acts_created += 1

            for number, heading, summary, keywords in act_data["sections"]:
                _section, created = LegalSection.objects.get_or_create(
                    act=act,
                    section_number=LegalSection.normalize_section_number(number),
                    defaults={
                        "heading": heading,
                        "summary": summary,
                        "keywords": keywords,
                        "source_url": act_data["pdf"],
                        "is_verified": True,
                        "verified_on": VERIFIED_ON,
                    },
                )
                if created:
                    sections_created += 1
                else:
                    sections_existing += 1  # left untouched

        self.stdout.write(
            self.style.SUCCESS(
                f"Legal acts created: {acts_created}. Sections created: {sections_created}, "
                f"already present (unchanged): {sections_existing}."
            )
        )
