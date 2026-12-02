import re
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.generic import CreateView, DetailView, ListView

from accounts.mixins import OrgRequiredMixin
from .billing_templates import get_template, get_template_choices
from .excel_export import build_project_workbook, build_section_workbook
from .forms import BillingBlockCreateForm, DocumentUploadForm, PhaseForm, ProjectForm, SectionForm, SubSplitForm
from .models import ActivityLog, BillingBlock, BillingRow, Document, Phase, Project, Section, SubSplit
from .templatetags.work_extras import inr


def _safe_filename(name):
    return re.sub(r'[^A-Za-z0-9 _-]', '', name).strip() or 'export'


def _xlsx_response(workbook, filename):
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{_safe_filename(filename)}.xlsx"'
    workbook.save(response)
    return response


def _log(project, actor, action, description, section=None):
    ActivityLog.objects.create(project=project, actor=actor, action=action, description=description[:500], section=section)


class ProjectListView(LoginRequiredMixin, ListView):
    model = Project
    template_name = 'work/project_list.html'
    context_object_name = 'projects'

    def get_queryset(self):
        return Project.objects.filter(organization=self.request.org)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['form'] = ProjectForm()
        return ctx


class ProjectCreateView(LoginRequiredMixin, OrgRequiredMixin, CreateView):
    model = Project
    form_class = ProjectForm
    template_name = 'work/project_form.html'

    def form_valid(self, form):
        form.instance.organization = self.request.org
        response = super().form_valid(form)
        if self.object.estimation_type == 'G2':
            phases = [
                Phase.objects.create(project=self.object, name='G1', percent=Decimal('50'), order=0),
                Phase.objects.create(project=self.object, name='G2', percent=Decimal('50'), order=1),
            ]
        else:
            # Single implicit phase, kept invisible in the UI (no wrapper block) — sections
            # render directly, matching the pre-Phase layout. Name only matters in admin.
            phase_name = 'G1' if self.object.estimation_type == 'G1' else 'Main'
            phases = [Phase.objects.create(project=self.object, name=phase_name, percent=Decimal('100'), order=0)]
        _log(self.object, self.request.user, 'add', f'Created project "{self.object.name}" ({self.object.get_estimation_type_display()}), total budget ₹{inr(self.object.total_budget)}')
        for phase in phases:
            _log(self.object, self.request.user, 'add', f'Added phase "{phase.name}" — {phase.percent}% of project (₹{inr(phase.amount)})')
        return response

    def get_success_url(self):
        return f'/projects/{self.object.pk}/'


class ProjectDetailView(LoginRequiredMixin, DetailView):
    model = Project
    template_name = 'work/project_detail.html'
    context_object_name = 'project'

    def get_queryset(self):
        return Project.objects.filter(organization=self.request.org)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['section_form'] = SectionForm()
        ctx['subsplit_form'] = SubSplitForm()
        ctx['block_form'] = BillingBlockCreateForm()
        ctx['document_form'] = DocumentUploadForm()
        ctx['material_templates'] = get_template_choices('material')
        ctx['worker_templates'] = get_template_choices('worker')
        return ctx


def _get_project_or_404(request, project_id):
    return get_object_or_404(Project, pk=project_id, organization=request.org)


def _is_ajax(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def _render_section_html(request, section):
    return render_to_string('work/_section_block.html', {
        'section': section,
        'material_templates': get_template_choices('material'),
        'worker_templates': get_template_choices('worker'),
        'document_form': DocumentUploadForm(),
    }, request=request)


def _render_phase_html(request, phase):
    return render_to_string('work/_phase_block.html', {
        'phase': phase,
        'material_templates': get_template_choices('material'),
        'worker_templates': get_template_choices('worker'),
        'document_form': DocumentUploadForm(),
    }, request=request)


def _render_budget_bar_html(request, project):
    return render_to_string('work/_work_budget_bar.html', {'project': project}, request=request)


def _ajax_section_response(request, section, is_new=False):
    return JsonResponse({
        'ok': True,
        'is_new': is_new,
        'section_id': section.pk,
        'phase_id': section.phase_id,
        'section_html': _render_section_html(request, section),
        'budget_html': _render_budget_bar_html(request, section.project),
    })


def _ajax_phase_response(request, phase):
    return JsonResponse({
        'ok': True,
        'phase_id': phase.pk,
        'phase_html': _render_phase_html(request, phase),
        'budget_html': _render_budget_bar_html(request, phase.project),
    })


def _ajax_error(error):
    return JsonResponse({'ok': False, 'error': error})


def _get_phase_or_404(request, phase_id):
    return get_object_or_404(Phase, pk=phase_id, project__organization=request.org)


def edit_phase(request, phase_id):
    phase = _get_phase_or_404(request, phase_id)
    if request.method == 'POST':
        old_percent, old_amount = phase.percent, phase.amount
        form = PhaseForm(request.POST, instance=phase)
        if form.is_valid():
            form.save()
            if phase.percent != old_percent:
                _log(phase.project, request.user, 'edit', f'Phase "{phase.name}" changed: {old_percent}% (₹{inr(old_amount)}) → {phase.percent}% (₹{inr(phase.amount)})')
            if _is_ajax(request):
                return _ajax_phase_response(request, phase)
        else:
            error = 'Could not update phase — check the form.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
    return redirect('project_detail', pk=phase.project.pk)


def add_section(request, phase_id):
    phase = _get_phase_or_404(request, phase_id)
    if request.method == 'POST':
        form = SectionForm(request.POST)
        if form.is_valid():
            section = form.save(commit=False)
            section.phase = phase
            section.save()
            _log(phase.project, request.user, 'add', f'Added section "{section.name}" — {section.percent}% of phase (₹{inr(section.amount)})', section=section)
            if _is_ajax(request):
                return _ajax_section_response(request, section, is_new=True)
        else:
            error = 'Could not add section — check the form.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
    return redirect('project_detail', pk=phase.project.pk)


def add_subsplit(request, section_id):
    section = get_object_or_404(Section, pk=section_id, phase__project__organization=request.org)
    if request.method == 'POST':
        form = SubSplitForm(request.POST)
        if form.is_valid():
            subsplit = form.save(commit=False)
            subsplit.section = section
            subsplit.save()
            _log(section.project, request.user, 'add', f'Added sub split "{subsplit.name}" to section "{section.name}" — {subsplit.percent}% (₹{inr(subsplit.amount)})', section=section)
            if _is_ajax(request):
                return _ajax_section_response(request, section)
        else:
            error = 'Could not add sub split — check the form.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
    return redirect('project_detail', pk=section.project.pk)


def edit_section(request, section_id):
    section = get_object_or_404(Section, pk=section_id, phase__project__organization=request.org)
    if request.method == 'POST':
        old_name, old_percent, old_amount = section.name, section.percent, section.amount
        form = SectionForm(request.POST, instance=section)
        if form.is_valid():
            form.save()
            changes = []
            if section.name != old_name:
                changes.append(f'name "{old_name}" → "{section.name}"')
            if section.percent != old_percent:
                changes.append(f'{old_percent}% (₹{inr(old_amount)}) → {section.percent}% (₹{inr(section.amount)})')
            if changes:
                _log(section.project, request.user, 'edit', f'Section "{old_name}" edited: ' + '; '.join(changes), section=section)
            if _is_ajax(request):
                return _ajax_section_response(request, section)
        else:
            error = 'Could not update section — check the form.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
    return redirect('project_detail', pk=section.project.pk)


def edit_subsplit(request, subsplit_id):
    subsplit = get_object_or_404(SubSplit, pk=subsplit_id, section__phase__project__organization=request.org)
    if request.method == 'POST':
        old_name, old_percent, old_amount = subsplit.name, subsplit.percent, subsplit.amount
        form = SubSplitForm(request.POST, instance=subsplit)
        if form.is_valid():
            form.save()
            changes = []
            if subsplit.name != old_name:
                changes.append(f'name "{old_name}" → "{subsplit.name}"')
            if subsplit.percent != old_percent:
                changes.append(f'{old_percent}% (₹{inr(old_amount)}) → {subsplit.percent}% (₹{inr(subsplit.amount)})')
            if changes:
                _log(subsplit.section.project, request.user, 'edit', f'Sub split "{old_name}" edited: ' + '; '.join(changes), section=subsplit.section)
            if _is_ajax(request):
                return _ajax_section_response(request, subsplit.section)
        else:
            error = 'Could not update sub split — check the form.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
    return redirect('project_detail', pk=subsplit.section.project.pk)


def delete_subsplit(request, subsplit_id):
    subsplit = get_object_or_404(SubSplit, pk=subsplit_id, section__phase__project__organization=request.org)
    section = subsplit.section
    project_pk = section.project.pk
    if request.method == 'POST':
        name = subsplit.name
        subsplit.delete()
        _log(section.project, request.user, 'delete', f'Deleted sub split "{name}" from section "{section.name}"', section=section)
        if _is_ajax(request):
            return _ajax_section_response(request, section)
    return redirect('project_detail', pk=project_pk)


def edit_billing_row(request, row_id):
    row = get_object_or_404(BillingRow, pk=row_id, block__subsplit__section__phase__project__organization=request.org)
    if request.method == 'POST':
        old_values = dict(row.values)
        values = dict(row.values)
        for col in row.block.columns:
            if col == 'S.No':
                continue  # S.No stays as originally assigned, not user-editable
            values[col] = request.POST.get(col, '').strip()
        row.values = values
        row.save()
        changes = [f'{col}: "{old_values.get(col, "")}" → "{new}"' for col, new in values.items() if new != old_values.get(col, '')]
        if changes:
            section = row.block.subsplit.section
            _log(section.project, request.user, 'edit', f'Row edited in {row.block.get_block_type_display()} block ("{row.block.subsplit.name}"): ' + '; '.join(changes), section=section)
        if _is_ajax(request):
            return _ajax_section_response(request, row.block.subsplit.section)
    return redirect('project_detail', pk=row.block.subsplit.section.project.pk)


def add_billing_block(request, subsplit_id):
    subsplit = get_object_or_404(SubSplit, pk=subsplit_id, section__phase__project__organization=request.org)
    if request.method == 'POST':
        form = BillingBlockCreateForm(request.POST)
        if form.is_valid():
            block_type = form.cleaned_data['block_type']
            template_name = form.cleaned_data['template_name']
            if subsplit.billing_blocks.filter(block_type=block_type).exists():
                error = f'This sub split already has a {block_type} block — only one of each is allowed.'
                if _is_ajax(request):
                    return _ajax_error(error)
                messages.error(request, error)
            else:
                template = get_template(block_type, template_name)
                if template:
                    block = BillingBlock.objects.create(
                        subsplit=subsplit,
                        block_type=block_type,
                        template_name=template_name,
                        columns=template['columns'],
                        amount_column=template['amount_column'],
                    )
                    _log(subsplit.section.project, request.user, 'add', f'Added {block.get_block_type_display()} block "{template_name}" to sub split "{subsplit.name}"', section=subsplit.section)
                    if _is_ajax(request):
                        return _ajax_section_response(request, subsplit.section)
                else:
                    error = 'Unknown template for that block type.'
                    if _is_ajax(request):
                        return _ajax_error(error)
                    messages.error(request, error)
        else:
            error = 'Could not add block — check the form.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
    return redirect('project_detail', pk=subsplit.section.project.pk)


def edit_billing_block(request, block_id):
    block = get_object_or_404(BillingBlock, pk=block_id, subsplit__section__phase__project__organization=request.org)
    project_pk = block.subsplit.section.project.pk
    if block.rows.exists():
        error = 'Cannot change block type once entries have been added — delete the entries first.'
        if _is_ajax(request):
            return _ajax_error(error)
        messages.error(request, error)
        return redirect('project_detail', pk=project_pk)
    if request.method == 'POST':
        old_template_name = block.template_name
        form = BillingBlockCreateForm(request.POST)
        if form.is_valid():
            block_type = form.cleaned_data['block_type']
            template_name = form.cleaned_data['template_name']
            if block.subsplit.billing_blocks.exclude(pk=block.pk).filter(block_type=block_type).exists():
                error = f'This sub split already has a {block_type} block — only one of each is allowed.'
                if _is_ajax(request):
                    return _ajax_error(error)
                messages.error(request, error)
            else:
                template = get_template(block_type, template_name)
                if template:
                    block.block_type = block_type
                    block.template_name = template_name
                    block.columns = template['columns']
                    block.amount_column = template['amount_column']
                    block.save()
                    _log(block.subsplit.section.project, request.user, 'edit', f'Block on sub split "{block.subsplit.name}" changed template: "{old_template_name}" → "{template_name}"', section=block.subsplit.section)
                    if _is_ajax(request):
                        return _ajax_section_response(request, block.subsplit.section)
                else:
                    error = 'Unknown template for that block type.'
                    if _is_ajax(request):
                        return _ajax_error(error)
                    messages.error(request, error)
        else:
            error = 'Could not update block — check the form.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
    return redirect('project_detail', pk=project_pk)


def add_block_column(request, block_id):
    block = get_object_or_404(BillingBlock, pk=block_id, subsplit__section__phase__project__organization=request.org)
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        if not name:
            error = 'Column name cannot be empty.'
        elif name in block.columns:
            error = f'"{name}" already exists on this block.'
        else:
            error = None
        if error:
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
        else:
            # New column simply appends — existing rows render blank for it via
            # the get_item filter's default, no backfill needed.
            block.columns = block.columns + [name]
            block.save()
            _log(block.subsplit.section.project, request.user, 'add', f'Added column "{name}" to {block.get_block_type_display()} block on "{block.subsplit.name}"', section=block.subsplit.section)
            if _is_ajax(request):
                return _ajax_section_response(request, block.subsplit.section)
    return redirect('project_detail', pk=block.subsplit.section.project.pk)


def remove_block_column(request, block_id):
    block = get_object_or_404(BillingBlock, pk=block_id, subsplit__section__phase__project__organization=request.org)
    if request.method == 'POST':
        name = request.POST.get('name', '')
        if name not in block.columns:
            error = 'Column not found.'
        elif name == 'S.No':
            error = 'S.No cannot be removed.'
        elif name in block.linked_columns:
            error = f'"{name}" is linked to this block’s amount calculation and cannot be removed.'
        else:
            error = None
        if error:
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
        else:
            block.columns = [c for c in block.columns if c != name]
            block.save()
            for row in block.rows.all():
                if name in row.values:
                    values = dict(row.values)
                    values.pop(name)
                    row.values = values
                    row.save()
            _log(block.subsplit.section.project, request.user, 'delete', f'Removed column "{name}" from {block.get_block_type_display()} block on "{block.subsplit.name}"', section=block.subsplit.section)
            if _is_ajax(request):
                return _ajax_section_response(request, block.subsplit.section)
    return redirect('project_detail', pk=block.subsplit.section.project.pk)


def add_billing_row(request, block_id):
    block = get_object_or_404(BillingBlock, pk=block_id, subsplit__section__phase__project__organization=request.org)
    if request.method == 'POST':
        values = {col: request.POST.get(col, '').strip() for col in block.columns}
        if not any(v for col, v in values.items() if col != 'S.No'):
            error = 'Cannot add an empty row — fill in at least one field.'
            if _is_ajax(request):
                return _ajax_error(error)
            messages.error(request, error)
            return redirect('project_detail', pk=block.subsplit.section.project.pk)
        next_order = (block.rows.count() or 0) + 1
        values.setdefault('S.No', str(next_order))
        BillingRow.objects.create(block=block, values=values, order=next_order)
        summary = ', '.join(f'{col}: {v}' for col, v in values.items() if col != 'S.No' and v)
        _log(block.subsplit.section.project, request.user, 'add', f'Added row to {block.get_block_type_display()} block ("{block.subsplit.name}"): {summary}', section=block.subsplit.section)
        if _is_ajax(request):
            return _ajax_section_response(request, block.subsplit.section)
    return redirect('project_detail', pk=block.subsplit.section.project.pk)


def delete_billing_row(request, row_id):
    row = get_object_or_404(BillingRow, pk=row_id, block__subsplit__section__phase__project__organization=request.org)
    project_pk = row.block.subsplit.section.project.pk
    section = row.block.subsplit.section
    block = row.block
    if request.method == 'POST':
        summary = ', '.join(f'{col}: {v}' for col, v in row.values.items() if col != 'S.No' and v)
        row.delete()
        _log(section.project, request.user, 'delete', f'Deleted row from {block.get_block_type_display()} block ("{block.subsplit.name}"): {summary}', section=section)
        if _is_ajax(request):
            return _ajax_section_response(request, section)
    return redirect('project_detail', pk=project_pk)


def upload_document(request, section_id):
    section = get_object_or_404(Section, pk=section_id, phase__project__organization=request.org)
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.project = section.project
            doc.section = section
            doc.uploaded_by = request.user
            doc.save()
        else:
            messages.error(request, 'Could not upload document — choose a file.')
    return redirect('project_detail', pk=section.project.pk)


def upload_project_document(request, project_id):
    project = _get_project_or_404(request, project_id)
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            doc = form.save(commit=False)
            doc.project = project
            doc.uploaded_by = request.user
            doc.save()
        else:
            messages.error(request, 'Could not upload document — choose a file.')
    return redirect('project_documents', pk=project.pk)


def delete_document(request, doc_id):
    doc = get_object_or_404(Document, pk=doc_id, project__organization=request.org)
    project_pk = doc.project.pk
    came_from = request.POST.get('came_from', 'project_documents')
    if request.method == 'POST':
        doc.file.delete(save=False)
        doc.delete()
    if came_from == 'project_detail':
        return redirect('project_detail', pk=project_pk)
    return redirect('project_documents', pk=project_pk)


class ProjectDocumentsView(LoginRequiredMixin, DetailView):
    model = Project
    template_name = 'work/project_documents.html'
    context_object_name = 'project'

    def get_queryset(self):
        return Project.objects.filter(organization=self.request.org)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['document_form'] = DocumentUploadForm()
        ctx['project_level_documents'] = self.object.documents.filter(section__isnull=True)
        ctx['sections_with_documents'] = self.object.all_sections
        return ctx


def export_project_excel(request, project_id):
    project = _get_project_or_404(request, project_id)
    return _xlsx_response(build_project_workbook(project), project.name)


def export_section_excel(request, section_id):
    section = get_object_or_404(Section, pk=section_id, phase__project__organization=request.org)
    return _xlsx_response(build_section_workbook(section), section.name)


class ProjectActivityView(LoginRequiredMixin, DetailView):
    model = Project
    template_name = 'work/project_activity.html'
    context_object_name = 'project'

    def get_queryset(self):
        return Project.objects.filter(organization=self.request.org)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        logs = self.object.activity_logs.select_related('actor', 'section').all()
        ctx['general_logs'] = [log for log in logs if log.section_id is None]
        sections_by_id = {s.pk: s for s in self.object.all_sections}
        grouped = {}
        for log in logs:
            if log.section_id is not None and log.section_id in sections_by_id:
                grouped.setdefault(log.section_id, []).append(log)
        # Ordered by the section's own position in the work tree, not by log recency,
        # so this reads the same way the Work tab itself is laid out.
        ctx['grouped_logs'] = [
            (section, grouped[section.pk]) for section in self.object.all_sections if section.pk in grouped
        ]
        return ctx
