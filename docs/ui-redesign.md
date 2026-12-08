# LexChamber — UI Redesign

The interface was redesigned from a basic Bootstrap CRUD look into a law-chamber
product style. **No existing page, URL or behaviour was removed**: every
existing template still works, and the old shared CSS class names were kept and
restyled.

## 1. Design identity

| Token | Value | Use |
|---|---|---|
| Deep navy | `#17283D` | Sidebar, primary buttons, headings |
| Muted gold | `#C7A15A` | Accents, active menu item, highlights |
| Light ivory | `#F7F7F4` | Page background |
| White | `#FFFFFF` | Cards |
| Dark slate | `#1F2A37` | Body text |

- **Typography:** headings use a serif stack (Iowan Old Style / Palatino /
  Georgia) for a legal, formal feel; body text uses the system sans-serif
  (Segoe UI on Windows). No web fonts are downloaded.
- **Icons:** [Bootstrap Icons 1.11.3](https://icons.getbootstrap.com/) from the
  jsDelivr CDN, loaded with a Subresource Integrity hash like Bootstrap itself.
- **Charts:** pure HTML/CSS bars. No chart library was added.

All styles live in `static/css/style.css` (CSS variables at the top).

## 2. Layout (`templates/base.html`)

| Part | What it does |
|---|---|
| Sidebar | Navy, grouped menu (Overview, Chamber, Case Work, Reference). The active item gets a gold bar. On phones it slides in from the left (☰ button). A module whose URLs do not exist yet still shows a disabled "Pending" item, as before. |
| Top bar | Global search box, **Quick Add** menu (client, advocate, case, hearing, task, document), user menu with Logout (still a POST form with CSRF). |
| Breadcrumbs | Built automatically from the URL name by `dashboard/context_processors.py`, e.g. *Dashboard / Cases / Edit*. |
| Toasts | Django messages appear as toast notifications (top right). Success/info toasts hide after 6 s; warnings and errors stay until closed. |
| Confirmation dialog | Any `<form data-confirm="…">` opens a Bootstrap modal instead of the browser's `confirm()` (used for deleting notes and resetting a hearing outcome). Full confirmation **pages** for deleting clients/hearings/tasks/documents and closing cases are unchanged. |
| Loading states | A thin gold progress bar appears while a page loads; the clicked submit button shows a spinner and is disabled to prevent double submission. |
| Empty states | `lex-empty-state` blocks now show an icon and short guidance. |
| Footer | Unchanged text. |

## 3. Pages

| Page | Changes |
|---|---|
| Login | Split screen: navy brand panel with chamber features on the left, sign-in card on the right (brand panel hidden on phones). Same form, same errors, same CSRF. |
| Dashboard | Welcome banner with date and quick actions; 8 KPI cards; Today's Hearings; Upcoming Hearings table; 4 charts; Recent Cases, Recently Added Clients, Pending Tasks, Recent Activities. See `docs/new-features.md`. |
| Clients | Avatar initials, case count column, profile page with associated cases and hearing history. |
| Advocates | Avatar initials, active case column, profile with workload figures, upcoming hearings and assigned cases. |
| Cases | Filters (status, type, priority), priority/status badges, redesigned case file page (documents, tasks, internal notes, timeline). |
| Hearings | Status column, link to a new hearing detail page, Court Diary button. |
| Legal Library | New page headers and notice style; all search/linking behaviour unchanged. |
| Forms | Consistent card, required-field note and action bar (`lex-form-card`, `lex-form-actions`). |

## 4. Shared building blocks

| Class / file | Purpose |
|---|---|
| `lex-page-header`, `lex-eyebrow` | Page title row with a small gold section label |
| `lex-card`, `lex-card-header` | White cards with soft shadow |
| `lex-table` | Table style (kept name) |
| `lex-badge lex-badge-<value>` | Status/priority badges, produced by the `status_badge` filter in `dashboard/templatetags/lex_ui.py` |
| `lex-stat-card`, `lex-metric-card` | KPI cards |
| `lex-list` | Compact lists used on dashboard and detail pages |
| `lex-timeline` | Case timeline |
| `lex-cal-*` | Court Diary calendar grid |
| `templates/partials/pagination_qs.html` | Pagination that keeps all filters (`{% querystring %}`) |

## 5. Responsive and print

- Below 992 px the sidebar becomes an off-canvas drawer with a backdrop.
- Tables scroll horizontally inside `.table-responsive`.
- `@media print` hides the sidebar, top bar, buttons and toasts, so any page
  (especially **Reports**) prints cleanly.

## 6. Compatibility notes

- Templates that existed before still extend `base.html` and use
  `{% block content %}`; the login page overrides `{% block layout %}`.
- Text that existing tests look for (e.g. "Welcome to LexChamber",
  "Close Case", "Pending integration") was kept.
- Nothing in the redesign is needed for the app to work without JavaScript:
  forms still submit normally and confirmation pages still exist.
