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
   — **built** (see `work` app). Full CRUD is working end to end:
   - Project create via modal (intake form: location, customer name/mobile,
     estimation type G1/G2/custom + work type, area×rate auto-calculated
     total, notes). `total_budget` is always derived in `Project.save()` —
     never directly editable.
   - Section / Sub Split: add + edit (name and % of parent budget), each
     with a live spent-vs-allocated rollup (`amount`/`spent`/`is_over_budget`
     properties on the model, non-blocking — overspend just shows a warning).
   - Billing blocks: one **material** + one **worker** block max per sub
     split, enforced server-side (`add_billing_block`/`edit_billing_block`
     reject duplicates, not just UI-hidden). Block type/template editable
     only while it has zero rows (`block.rows.exists()` guard). Templates
     live in `billing_templates.py` (6 material, 2 worker starting templates
     from the client spec's §2); columns are a JSONField per block so any
     instance's columns can diverge from its starting template.
   - Billing rows: add (collapsed `.row-add-panel` toggle, not shown by
     default), edit, delete (confirm dialog before delete). S.No
     auto-increments and is not user-editable. Qty/Nos × Price auto-computes
     into the amount column via `wireAutoCalc()` JS. Date-typed columns
     render as `<input type="date">`.
   - All ₹ amounts render through the `inr` template filter
     (`work/templatetags/work_extras.py`) — Indian lakh/crore comma grouping.
   - Section/sub split collapse state persists across full-page reloads via
     `localStorage` (`data-toggle-id` + `toggleBlock()`), since every
     add/edit is still a full-page POST+redirect, not AJAX.
   - **Known gap, not yet requested:** all Work Layer CRUD is full-page
     reload based, not AJAX. Policy Manager's finance module uses AJAX
     modals — same pattern could be ported here later if asked.
3. Users — org user management (invite/manage staff under an org) — **not started**
4. Document upload — per-section, grouped in a Documents view — **not started**
5. PDF export — at sub split, section, and whole-project level — **not started**

**Explicitly parked, not in scope yet:** SMS templates, Supplier settings.
Don't build these unless asked — they were deferred deliberately.

**Deferred, not blocking development:** production DNS (`*.cd.velq.in`),
wildcard SSL (DNS-01 challenge), and the Nginx block — all designed (see
§2b below) but not yet applied to the real server. Local dev work continues
without these; revisit when actually ready to deploy.

**Client spec reference:** `CivilDesk_WorkLayer_FinalSpec.md` (Work tab core
flow, billing templates, column editor, document upload, export). §8 of that
spec parks a few structural questions (worker block L/B/D columns vs simple
days×rate, nesting beyond 3 levels, template consolidation, GST billing) —
these do **not** block a first working version: the spec's own §2 already
gives concrete starting templates (2 worker, 6 material) and the column
editor lets any block's columns be renamed/added/removed per instance
regardless. Build against what's already decided; don't re-block on §8.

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
  (this is the actual security boundary, not the subdomain)
- `request.org_role` — `'owner'`, `'admin'`, or `'staff'`
- `request.is_org_admin` — `True` for owner/admin/superuser
- `request.subdomain_org` — org detected from the URL's subdomain (see below),
  not yet used to gate access, available for a future branded-login view

Superusers with a membership get `request.org` set from it. Superusers
without one are org-less (`request.org = None`).

### 2b. Subdomain Strategy (production)
CivilDesk uses **nested subdomains under its own short product code `cd`**,
never Policy Manager's flat `<org>.velq.in` pattern — the two must never be
confusable, by construction, not by convention:
- `cd.velq.in` — CivilDesk's own superadmin (Django `/admin/`)
- `<org-slug>.cd.velq.in` — a client org's portal, e.g. `vigneshconstruction.cd.velq.in`

This requires its own wildcard DNS record (`*.cd.velq.in`) and its own
wildcard SSL cert (DNS-01 challenge) — deliberately chosen so that
**Policy Manager's live Nginx config, DNS, and SSL never need to be
touched** to bring CivilDesk online. `get_subdomain_org()` in
`accounts/middleware.py` parses this pattern; verified against
`vigneshconstruction.cd.velq.in`, bare `cd.velq.in`, unknown orgs, and — to
confirm no cross-product collision is even possible — a flat
`<org>.velq.in`-shaped host, which correctly resolves to no org.

Any future product follows the same shape: `<shortcode>.velq.in` for its
superadmin, `<org>.<shortcode>.velq.in` for its clients. Each product's
subdomain infrastructure stays fully independent of every other product's —
no shared registry, no shared Nginx map to maintain.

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
Project                → belongs to org; area_sqft x rate_per_sqft = total_budget (derived, in save())
Section                → belongs to Project; % of project.total_budget → .amount / .spent / .is_over_budget
SubSplit               → belongs to Section; % of section.amount → same rollup properties
BillingBlock           → belongs to SubSplit; block_type material/worker, one of each max per sub split;
                          columns (JSONField list) + amount_column, editable only while it has zero rows
BillingRow             → belongs to BillingBlock; values (JSONField dict keyed by column name)
```
Key files: `work/models.py`, `work/views.py`, `work/billing_templates.py`
(starting column templates), `work/templatetags/work_extras.py` (`inr`
currency filter, `get_item` dict-lookup filter),
`work/templates/work/project_detail.html` (the main, most-iterated-on
template — collapsible sections/sub splits, inline edit forms, toggle-panel
add-row forms, all wired to the localStorage collapse-state script at the
bottom of the file).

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
