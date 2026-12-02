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
venv/bin/python manage.py runserver 0.0.0.0:8001
```
Port **8001** (Policy Manager owns 8000). Quick status/setup map: see `STATUS.md`.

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
   - **AJAX (done)** for section/sub split/billing block/billing row
     add+edit+delete: server detects `X-Requested-With: XMLHttpRequest`
     and returns `JsonResponse({'ok', 'is_new', 'section_id',
     'section_html', 'budget_html'})` instead of redirecting; non-AJAX
     POST (JS disabled) still gets the original full-page redirect —
     both paths share the same view functions in `work/views.py`. The
     affected `<section>` subtree and the top budget bar are the unit of
     re-render: `work/templates/work/_section_block.html` and
     `_work_budget_bar.html` are the extracted partials, rendered via
     `render_to_string(..., request=request)` so `{% csrf_token %}` and
     `{% url %}` resolve normally, and reused by `ProjectDetailView`'s
     full-page render too — one template, two callers, so they can never
     drift apart. Client JS (bottom of `project_detail.html`): any
     `form.ajax-form` submit is intercepted, posted via `fetch()`, and on
     success swaps `#work-budget-bar` and `#section-<id>` (or appends a
     brand-new section when `is_new`); on failure shows an inline
     `.form-error` under the form — no page reload either way. Delete
     forms use `data-confirm="..."` (not `onsubmit="return confirm()"`,
     which would let the submit still bubble to the delegated listener
     after Cancel). `wireNode(scope)` re-runs collapse-state, Qty×Price
     auto-calc, and material/worker template filtering for any newly
     inserted DOM — called both at `DOMContentLoaded` (scope=`document`)
     and after every AJAX swap (scope=new node), which is also why the
     old per-instance inline `<script>` calls were removed in favor of
     scanning by `data-amount-column` / `id^="block_type_"`. Document
     upload/delete forms were deliberately left as plain (non-AJAX) POSTs
     — out of scope for this pass.
   - **G1 vs G2 phase structure (built, 2026-08-09):** a `Phase` model now
     sits between `Project` and `Section` — see the Models Overview entry
     above for the full shape. User's own words confirming the requirement:
     "if i select g1 means, it as usual current flow, and if i select g2
     means, parent block with two sections g1 and g2, and g1 and g2 have
     current section and subsplit" — i.e. G1 (or custom) is unchanged
     (single implicit Phase, invisible wrapper); G2 gets two independent
     phase blocks ('G1' = ground+1st floor, 'G2' = the 2nd-floor addition),
     each with its own % of `project.total_budget`, its own section/sub
     split tree, and its own budget summary — confirmed via: "a building
     [has] ground floor and first floor, same concrete/painting/electrical
     work will [be] doing here, and for 2nd floor means same concept should
     include." `ProjectCreateView.form_valid` auto-creates the phase(s) —
     users never create a Phase directly, only edit its %
     (`edit_phase`/`PhaseForm`, only exposed in the UI when
     `project.phases.count > 1`). `work/templates/work/_sections_list.html`
     factors out the section-list-plus-add-form markup shared by both the
     single-phase (included directly) and multi-phase (included from
     `_phase_block.html`) render paths, so they can't drift apart the way
     duplicating that markup would risk. Every org-isolation filter chain
     in `work/views.py` that touches `Section` or deeper gained one more
     `phase__` hop (e.g. `section__project__organization=` became
     `section__phase__project__organization=`) — **if you add a new
     Section-scoped view, remember the `phase__` hop.**
   - **10-digit mobile validation:** `Project.customer_mobile` has a
     `RegexValidator(r'^\d{10}$')` (model-level, so it also applies in
     Django admin) plus matching widget attrs
     (`maxlength`/`pattern`/`inputmode`) in `ProjectForm`. Still optional
     (`blank=True`) — validator only runs when non-empty.
   - **Over-allocation warning:** `Project.is_over_allocated` (
     `work_allocated > total_budget`) drives a red "⚠ over total budget"
     badge on the top budget bar's Allocated stat — separate from the
     existing per-section/sub-split spend-vs-allocated warning; this one
     fires at planning time, before anything is actually spent, e.g. when
     section %'s already add up to more than the project total.
   - **Live column editor (built, 2026-08-29):** a billing block's `columns`
     list is no longer frozen once rows exist. Two new endpoints,
     `add_block_column`/`remove_block_column` (`work/views.py`), both
     usable at any row count — this is the resolved shape of what the user
     asked for: "when initially going to add, we get it from template...
     after the one row or multiple row added, if i want new colum, then i
     can add, with empty values". Adding always succeeds (new rows render
     blank for it via the existing `get_item` filter default, no backfill
     needed). Removing is confirm-gated client-side
     (`data-confirm="Delete column ... will be lost."`, reusing the same
     `ajax-form`/`data-confirm` delegated-listener infrastructure as row
     delete — no new JS was needed) and additionally hard-blocked
     server-side for two cases, regardless of confirm: `S.No` (system-
     assigned), and anything in `BillingBlock.linked_columns` — the
     `amount_column` itself plus, only when a live Qty/Nos×Price auto-calc
     is actually wired up for this block (i.e. `wireAutoCalc()` in
     `project_detail.html` would find both), the Qty/Nos and Price columns
     feeding it. This came from the user's own follow-up: "some column are
     calculated with another colum, that also notify this coulumn is
     linked with this coukn values so cannot be removed." Column *rename*
     was discussed but dropped from this pass — the user's detailed
     follow-up only specified add (any time) and remove (confirm + linked-
     column protection), not rename; don't build rename without asking,
     since renaming would require re-keying every row's `values` JSON and
     wasn't part of what got confirmed.
   - **Empty-row bug fix (2026-08-29):** `add_billing_row` used to save
     whatever was posted with no check — submitting the add-row form with
     every field blank silently created a row of empty strings. Now rejects
     with "Cannot add an empty row" unless at least one non-`S.No` field is
     non-empty.
   - **Activity log (built, 2026-08-29, grouped by section 2026-08-30):** new
     `ActivityLog` model (`work/models.py`) — `project` FK (no direct
     `organization` FK, same precedent as `Document` — org isolation always
     goes through `project`, itself already org-filtered), `section` FK
     (nullable, `on_delete=SET_NULL` — blank means a project/phase-level
     action not tied to one section), `actor`, `action` (add/edit/delete),
     `description`, `created_at`. A `_log(project, actor, action,
     description, section=None)` helper in `work/views.py` is called from
     every mutating view: phase creation (project-level, no section — lands
     in the "General" bucket), section/sub split add + edit (diffs old→new
     name and/or percent+amount, only logging fields that actually
     changed — a no-op edit writes nothing), billing block add + template
     change, column add/remove, and row add/edit (diffed field-by-field)/
     delete (with the row's values) — all of these pass `section=` since
     they're always reachable from one. Surfaced on a per-project
     **Activity** tab (`project_activity.html`, alongside Work/Documents),
     grouped into one collapsible block per section (ordered to match the
     Work tab's own section order, via `ctx['grouped_logs']` in
     `ProjectActivityView`) plus a "General" block for project/phase-level
     entries — the user asked for this explicitly after the flat feed
     shipped: "for updates or log, it shoud show with section of updates
     dynamicaly, so that easliy understood what was happendn with the
     seection." The original scope (which actions, how much detail) came
     from: "muthu added g1+g2 plan, and section added, subsection added,
     percenteage and amount added, amount changes, percentgage changes,
     deleted, rows and row values, column."
   - **Section-level over-allocation warning (built, 2026-08-30):**
     `Section.is_over_allocated` (`allocated > amount`, where `allocated`
     sums `sub.amount` across all its sub splits) mirrors
     `Project.is_over_allocated` one level down, surfaced as the same
     "⚠ over budget"-style warning badge on the section header in
     `_section_block.html`. Added because the project-level version had no
     counterpart at section scope: the user could allocate sub split %'s
     summing past 100% of the section with zero feedback ("i have added
     enough percentage... after tat i try to add the section no error or
     notificatio"). Same pattern could extend to `Phase.is_over_allocated`
     (sum of section amounts vs phase amount) if a G2 project ever needs
     it — not built yet since it wasn't asked for.
   - **Sub split delete (built, 2026-08-30):** `delete_subsplit` view +
     URL — previously Section/SubSplit had edit but no delete at all (only
     billing rows and documents could be deleted). Confirm-gated client-
     side (same `data-confirm` pattern as row delete), cascades to the sub
     split's billing blocks/rows via the existing FK `on_delete=CASCADE`
     chain. Section delete itself is still not built — only asked for sub
     split ("subsection") deletion this round.
   - **`toggleBlock`/`applyCollapseState` moved to `base_work.html`
     (2026-08-30):** these were only ever defined inside
     `project_detail.html`'s inline `<script>`, so the identical
     `onclick="toggleBlock(...)"` collapsible headers already used on the
     Documents tab (`project_documents.html`) — and now the new Activity
     tab — silently failed with a JS error and never actually collapsed.
     Moved both functions (unchanged) into `base_work.html`'s own
     `<script>` so every page that extends it gets working collapse/expand
     with the same `cd_open_<id>` localStorage persistence, for free.
3. Users — org user management (invite/manage staff under an org) — **not
   started**. Decided: admin creates accounts directly (no invite-email
   flow for now); admin + owner (not staff) can manage org users.
4. Document upload — per-section, grouped in a Documents view — **built**
   (see `Document` model in `work` app). Per-section "+ Upload doc" panel
   on the Work tab; a separate Documents tab (`project_documents.html`)
   groups files by section plus a project-level (no-section) bucket, with
   its own upload form. Delete has a confirm dialog. Files go through
   Django's `FileField` to `MEDIA_ROOT`/`media/documents/%Y/%m/`, served
   via `static()` in `civildesk/urls.py` when `DEBUG=True` — production
   file serving (nginx/S3/etc.) not yet decided.
5. Export — **Excel built (2026-08-30)**, PDF **not started** (user
   prioritized Excel: "mostly excel is good"). `work/excel_export.py`
   builds one continuous `openpyxl` worksheet — Section header row (name +
   %/amount/spent), then each Sub Split as a sub-header, then each billing
   block's own column headers + rows + a totals row, then on to the next
   Sub Split/Section — mirroring the Work tab's own nesting, per the
   client's own description: "header name and table results, then
   subsection header table results and continue." Two entry points:
   `export_project_excel` (all phases → all sections, phase headers only
   shown when `project.phases.count > 1`) and `export_section_excel` (one
   section down through its own sub splits/rows) — both requested
   directly: "if we download export of parent, all section with sub
   section information should come" / "when individual section downloaded
   it should show all detail row and column values." Download links: a
   project-level "⬇ Export Excel" button on the project detail page's top
   card, a per-section "⬇" icon in each section header
   (`_section_block.html`). Added `openpyxl` to `requirements.txt`. If PDF
   export is asked for later, reuse the same three-level nesting — it was
   explicitly confirmed as the right shape ("One page-section per Section,
   tables per block") before Excel ended up prioritized instead.

**Explicitly parked, not in scope yet:** SMS templates, Supplier settings.
Don't build these unless asked — they were deferred deliberately.

**Explicitly parked (user's own words, 2026-08-09):** app-wide, admin-panel-
configurable date display format — like policymanager has. User said "not
for entire application" right now; only the Work tab billing row Date
column got hardcoded to dd/mm/yyyy display (`indian_date` filter in
`work_extras.py`, applied in `_section_block.html`'s row-view cell —
storage stays ISO `YYYY-MM-DD` so the `<input type="date">` edit form
keeps prefilling correctly). If/when asked to build the real setting,
mirror whatever pattern policymanager used for its own per-org date-format
setting — don't invent a new one.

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
without one are org-less (`request.org = None`) — hit this in practice:
logging in as the org-less `admin` superuser and creating a Project threw
a raw `IntegrityError` (`NOT NULL constraint failed: work_project.
organization_id`) because `ProjectCreateView.form_valid` assigned
`request.org` straight into the new row. Fixed with `OrgRequiredMixin`
(`accounts/mixins.py`, same pattern as `OrgAdminMixin`) — redirects to
the dashboard with a message instead of crashing. **Any view that
assigns `request.org` directly onto a new object (not just filtering an
existing queryset) needs this mixin** — filtering-only views degrade
safely to an empty queryset when `request.org` is `None`, but a bare
assignment does not.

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
Phase                  → belongs to Project; % of project.total_budget → .amount / .spent / .is_over_budget.
                          Auto-created at project creation, never user-added: G1/custom → one Phase
                          ('G1'/'Main', 100%, kept invisible in the UI — sections render directly,
                          identical to the pre-Phase layout); G2 → two Phases ('G1' ground+1st, 'G2' the
                          2nd-floor addition, default 50/50%, user-editable), each rendered as its own
                          top-level block with its own section/sub split tree and its own budget summary.
                          See "G1 vs G2 phase structure" under Current Scope item 2 above for the full rationale.
Section                → belongs to Phase (not Project directly — use section.project, a property that
                          resolves via phase, for the common case); % of phase.amount → .amount/.spent/
                          .is_over_budget
SubSplit               → belongs to Section; % of section.amount → same rollup properties
BillingBlock           → belongs to SubSplit; block_type material/worker, one of each max per sub split;
                          columns (JSONField list) + amount_column, editable only while it has zero rows
BillingRow             → belongs to BillingBlock; values (JSONField dict keyed by column name)
Document                → belongs to Project, optional Section FK (null = project-level doc);
                          FileField + original_filename, uploaded_by, uploaded_at
ActivityLog             → belongs to Project (no direct organization FK, same precedent as Document);
                          actor, action (add/edit/delete), description, created_at. Written by a
                          `_log()` helper called from every mutating view in work/views.py. Surfaced
                          on the per-project Activity tab.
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
