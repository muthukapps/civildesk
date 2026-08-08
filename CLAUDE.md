# CivilDesk — Project Rules for Claude

## Project Overview
Django 5.2 multi-tenant SaaS for construction project/budget tracking.
Sister project to `policymanager` — same author, same architectural
conventions (org isolation, role-based access), separate codebase and
separate deploy. Do not assume shared infrastructure between the two.

Python venv at `venv/bin/python`.

## Start Server
```bash
cd /home/muthu/projects/civildesk
venv/bin/python manage.py runserver 0.0.0.0:8000
```

## Current Scope (agreed, in order)
1. Org + role (done — see `accounts` app)
2. Work tab — Project → Section → Sub Split → Material/Worker billing blocks
   (dynamic names, % of parent budget, editable column templates per block)
3. Users — org user management (invite/manage staff under an org)
4. Document upload — per-section, grouped in a Documents view
5. PDF export — at sub split, section, and whole-project level

**Explicitly parked, not in scope yet:** SMS templates, Supplier settings.
Don't build these unless asked — they were deferred deliberately.

## Critical Rules — Never Break These

### 1. Org Isolation (Most Important)
Every queryset MUST be filtered by organization.
```python
# CORRECT
Project.objects.filter(organization=request.org)

# WRONG — never do this
Project.objects.all()
```

### 2. Middleware Sets request.org
`accounts/middleware.py` (`OrganizationMiddleware`) sets, on every request:
- `request.org` — current user's org from their `OrganizationMembership`
- `request.org_role` — `'owner'`, `'admin'`, or `'staff'`
- `request.is_org_admin` — `True` for owner/admin/superuser

Superusers with a membership get `request.org` set from it. Superusers
without one are org-less (`request.org = None`).

### 3. Role Access
Not yet finalized per-screen — decide as each feature is built:
- **Staff** → default assumption: work tab data entry (add sections, rows)
- **Admin/Owner** → + org settings, user management
Confirm the exact boundary with the user before assuming — don't guess.

### 4. No Module System (unlike policymanager)
CivilDesk has no `OrganizationModule` / feature-flag system. Every feature
in scope is on for every org. Don't port `ModuleRequiredMixin` from
policymanager unless the user explicitly asks for per-org feature flags.

### 5. Forms Take organization kwarg
Any form that creates/edits org-scoped data must take an `organization`
kwarg and use it to scope querysets/choices — same convention as
policymanager.

## When Adding Any New Model — Mandatory Checklist
1. **Org isolation** — model has `organization` FK; every queryset filters by it
2. **Admin registration** — registered in the app's `admin.py` with useful
   `list_display`, `list_filter`, `search_fields`
3. **Views filter by org** — no view ever queries without `organization=request.org`
4. **Role check** — staff-accessible or admin/owner only? Use `OrgAdminMixin`
   (`accounts/mixins.py`) if admin-only
5. **Tests** — create, list (org A cannot see org B data), role block if
   admin-only

## Models Overview (current)
```
Organization           → top-level tenant
OrganizationMembership → user belongs to org with role (owner/admin/staff)
```
Work Layer models (Project, Section, SubSplit, billing rows) not yet built —
design pending decisions on worker-block structure and nesting depth (see
original spec discussion) before implementing.

## Database
SQLite in development: `db.sqlite3`. Production DB choice not yet decided —
don't assume PostgreSQL/Hetzner until confirmed, this is a separate deploy
from policymanager.

## Common Mistakes to Avoid (carried over from policymanager, still apply)
- Never use `unique=True` alone on fields needing per-org uniqueness
  → use `unique_together = ('organization', 'field_name')`
- Never use `Meta.fields = []` in a ModelForm — breaks `construct_instance`
  → use `Meta.fields = None` + `Meta.exclude = [...]`
- Never import from `views.py` inside `admin.py` — causes startup errors
- Never add a new model without registering it in `admin.py`
- Never add a new model without filtering all its views by organization
