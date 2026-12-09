# WakeelGarh — Project Overview

## 1. Project Introduction

WakeelGarh is a web-based management system for a Pakistani law chamber. It
helps chamber staff keep their clients, advocates, legal cases, hearing dates
and the related Pakistani legal Acts and Sections in one organised place,
instead of in paper files, diaries and spreadsheets.

It is developed as a university semester project by a team of five members
using Python and the Django web framework.

## 2. Problem Statement

Many small law chambers in Pakistan still manage their work manually:

- Client and case details are kept in paper files that are hard to search.
- Hearing dates are written in diaries, so hearings can be missed.
- It is difficult to see which advocate is handling which case.
- Looking up the legal sections linked to a case takes time.
- The chamber has no quick overview of its total workload.

## 3. Project Objectives

1. Provide a secure login so that only authorised chamber staff can use the system.
2. Store and manage client and advocate records.
3. Register legal cases and link each case to a client and an advocate.
4. Maintain a reference list of Pakistani legal Acts and Sections.
5. Link cases to the legal sections that the staff select for them.
6. Schedule court hearings and show upcoming hearings clearly.
7. Show a dashboard summarising the chamber's current workload.

## 4. Project Scope

**In scope**

- Staff login and logout.
- Dashboard with summary counts and upcoming hearings.
- Add, view, edit and delete clients and advocates.
- Add, view, edit and delete case files.
- Reference records of legal Acts and Sections.
- Manually linking cases to legal sections.
- Scheduling and listing court hearings.

**Out of scope** — see *Project Limitations* below.

## 5. Main Features

| Module          | Feature                                                   | Member   |
|-----------------|-----------------------------------------------------------|----------|
| Accounts        | Secure staff login/logout using Django authentication     | Member 1 |
| Dashboard       | Summary cards and upcoming hearings table                 | Member 1 |
| Clients         | Client records management                                 | Member 2 |
| Advocates       | Advocate records management                               | Member 2 |
| Cases           | Case file management                                      | Member 3 |
| Legal Sections  | Pakistani Acts and Sections reference; case linking       | Member 4 |
| Hearings        | Court hearing schedule                                    | Member 5 |

**Important:** WakeelGarh provides legal *reference information* only. It does
not give legal advice, and it does **not** decide which legal section applies
to a case. Sections are linked to cases manually by chamber staff, based on the
professional judgement of the advocates.

## 6. Technology Stack

| Area            | Technology                              |
|-----------------|-----------------------------------------|
| Language        | Python 3.12                             |
| Web framework   | Django 5.2 LTS                          |
| Database        | SQLite                                  |
| Frontend        | HTML5, CSS3, Bootstrap 5, vanilla JavaScript |
| Tooling         | uv (packages), Ruff (lint/format), Git and GitHub |
| Testing         | Django `TestCase`                       |

## 7. Project Limitations

- No AI legal advice.
- No automatic legal-section recommendation.
- No live court scraping (hearing dates are entered manually).
- No online payments.
- No SMS/email gateway (no automatic hearing reminders).
- No mobile application (the website is mobile-friendly in a browser).
- No advanced multi-branch permissions (one staff role for the whole chamber).

## 8. Future Enhancements

- Hearing reminders by SMS or email.
- Separate roles for advocates, clerks and administrators.
- Document upload for case files (petitions, orders, evidence).
- Fee and invoice tracking.
- Reports (e.g. cases per advocate, hearings per month) with PDF export.
- Support for multiple chamber branches.
- Moving to PostgreSQL for larger deployments.
