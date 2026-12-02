# CivilDesk — Status & Handover

Read this first on a new machine. `CLAUDE.md` holds the coding rules and the
detailed per-feature design notes; this file is the quick map.
Last updated: 2026-10-20.

## What it is
Django 5.2 multi-tenant SaaS for construction project/budget tracking.
Sister project to Policy Manager (same author, same conventions) but a
**separate codebase, separate deploy, separate DB**. Nothing is shared.

## Set up on a new laptop
```bash
git clone <repo-url> civildesk && cd civildesk
python3 -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env          # fill SECRET_KEY etc. (.env is gitignored)
venv/bin/python manage.py migrate
venv/bin/python manage.py createsuperuser
venv/bin/python manage.py runserver 0.0.0.0:8001
```
- **Port 8001** — Policy Manager uses 8000, so don't run both on the same port.
- `db.sqlite3` and `media/` are gitignored: a fresh clone has an EMPTY database.
  Create an Organization + a user with an `OrganizationMembership` in Django
  admin (`/admin/`) before logging in. A superuser with no membership has no
  org and cannot create projects.
- Demo data on the old laptop: org "Rajan Constructions", user `muthu`
  (org user), `admin` (superuser, no org). Copy `db.sqlite3` and `media/`
  manually if the demo data is needed.

## Built (all working, smoke-tested 2026-10-20)
- Org + roles (owner/admin/staff), org isolation via `request.org`
- Work tab: Project → Phase → Section → Sub Split → Material/Worker billing
  blocks → rows. Full add/edit/delete with live budget rollups and over-budget warnings
- G1 vs G2 projects (G2 = two phase blocks, each with its own % and tree)
- Billing block templates (6 material, 2 worker), auto-calc Qty×Price, live
  column editor (add any time; remove with confirm + linked-column protection)
- AJAX saves (no page reload), Indian ₹ formatting, dd/mm/yyyy row dates
- Documents tab (per-section + project-level uploads)
- Activity tab (change log grouped by section)
- Excel export: whole project or a single section (`work/excel_export.py`)

## Not built / open
- Org user management (step 3) — create staff in Django admin for now
- PDF export; Section delete (only Sub Split delete exists); column rename
- Phase-level over-allocation warning (project + section have it)
- Parked on purpose: SMS templates, Supplier settings, app-wide date-format setting
- Per-screen role boundaries not finalized (confirm with owner before assuming)
- **No automated tests** (`manage.py test` runs 0)
- Production: DNS `*.cd.velq.in`, wildcard SSL, Nginx, media serving and
  production DB are designed (see `CLAUDE.md` §2b) but NOT applied

## Integrations
None external yet. No email, SMS, payment, or cloud storage. Files go to local `media/`.

## Gotchas
- Every queryset must filter by organization; any Section-scoped query needs the `phase__` hop.
- Views that assign `request.org` onto a new object need `OrgRequiredMixin`.
- Client spec: `CivilDesk_WorkLayer_FinalSpec.md` (not in this repo — ask the owner).
