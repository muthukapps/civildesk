from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.views.generic import CreateView, DetailView, ListView

from .billing_templates import get_template, get_template_choices
from .forms import BillingBlockCreateForm, ProjectForm, SectionForm, SubSplitForm
from .models import BillingBlock, BillingRow, Project, Section, SubSplit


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


class ProjectCreateView(LoginRequiredMixin, CreateView):
    model = Project
    form_class = ProjectForm
    template_name = 'work/project_form.html'

    def form_valid(self, form):
        form.instance.organization = self.request.org
        return super().form_valid(form)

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
        ctx['material_templates'] = get_template_choices('material')
        ctx['worker_templates'] = get_template_choices('worker')
        return ctx


def _get_project_or_404(request, project_id):
    return get_object_or_404(Project, pk=project_id, organization=request.org)


def add_section(request, project_id):
    project = _get_project_or_404(request, project_id)
    if request.method == 'POST':
        form = SectionForm(request.POST)
        if form.is_valid():
            section = form.save(commit=False)
            section.project = project
            section.save()
        else:
            messages.error(request, 'Could not add section — check the form.')
    return redirect('project_detail', pk=project.pk)


def add_subsplit(request, section_id):
    section = get_object_or_404(Section, pk=section_id, project__organization=request.org)
    if request.method == 'POST':
        form = SubSplitForm(request.POST)
        if form.is_valid():
            subsplit = form.save(commit=False)
            subsplit.section = section
            subsplit.save()
        else:
            messages.error(request, 'Could not add sub split — check the form.')
    return redirect('project_detail', pk=section.project.pk)


def edit_section(request, section_id):
    section = get_object_or_404(Section, pk=section_id, project__organization=request.org)
    if request.method == 'POST':
        form = SectionForm(request.POST, instance=section)
        if form.is_valid():
            form.save()
        else:
            messages.error(request, 'Could not update section — check the form.')
    return redirect('project_detail', pk=section.project.pk)


def edit_subsplit(request, subsplit_id):
    subsplit = get_object_or_404(SubSplit, pk=subsplit_id, section__project__organization=request.org)
    if request.method == 'POST':
        form = SubSplitForm(request.POST, instance=subsplit)
        if form.is_valid():
            form.save()
        else:
            messages.error(request, 'Could not update sub split — check the form.')
    return redirect('project_detail', pk=subsplit.section.project.pk)


def edit_billing_row(request, row_id):
    row = get_object_or_404(BillingRow, pk=row_id, block__subsplit__section__project__organization=request.org)
    if request.method == 'POST':
        values = dict(row.values)
        for col in row.block.columns:
            if col == 'S.No':
                continue  # S.No stays as originally assigned, not user-editable
            values[col] = request.POST.get(col, '').strip()
        row.values = values
        row.save()
    return redirect('project_detail', pk=row.block.subsplit.section.project.pk)


def add_billing_block(request, subsplit_id):
    subsplit = get_object_or_404(SubSplit, pk=subsplit_id, section__project__organization=request.org)
    if request.method == 'POST':
        form = BillingBlockCreateForm(request.POST)
        if form.is_valid():
            block_type = form.cleaned_data['block_type']
            template_name = form.cleaned_data['template_name']
            if subsplit.billing_blocks.filter(block_type=block_type).exists():
                messages.error(request, f'This sub split already has a {block_type} block — only one of each is allowed.')
            else:
                template = get_template(block_type, template_name)
                if template:
                    BillingBlock.objects.create(
                        subsplit=subsplit,
                        block_type=block_type,
                        template_name=template_name,
                        columns=template['columns'],
                        amount_column=template['amount_column'],
                    )
                else:
                    messages.error(request, 'Unknown template for that block type.')
        else:
            messages.error(request, 'Could not add block — check the form.')
    return redirect('project_detail', pk=subsplit.section.project.pk)


def edit_billing_block(request, block_id):
    block = get_object_or_404(BillingBlock, pk=block_id, subsplit__section__project__organization=request.org)
    project_pk = block.subsplit.section.project.pk
    if block.rows.exists():
        messages.error(request, 'Cannot change block type once entries have been added — delete the entries first.')
        return redirect('project_detail', pk=project_pk)
    if request.method == 'POST':
        form = BillingBlockCreateForm(request.POST)
        if form.is_valid():
            block_type = form.cleaned_data['block_type']
            template_name = form.cleaned_data['template_name']
            if block.subsplit.billing_blocks.exclude(pk=block.pk).filter(block_type=block_type).exists():
                messages.error(request, f'This sub split already has a {block_type} block — only one of each is allowed.')
            else:
                template = get_template(block_type, template_name)
                if template:
                    block.block_type = block_type
                    block.template_name = template_name
                    block.columns = template['columns']
                    block.amount_column = template['amount_column']
                    block.save()
                else:
                    messages.error(request, 'Unknown template for that block type.')
        else:
            messages.error(request, 'Could not update block — check the form.')
    return redirect('project_detail', pk=project_pk)


def add_billing_row(request, block_id):
    block = get_object_or_404(BillingBlock, pk=block_id, subsplit__section__project__organization=request.org)
    if request.method == 'POST':
        values = {col: request.POST.get(col, '').strip() for col in block.columns}
        next_order = (block.rows.count() or 0) + 1
        values.setdefault('S.No', str(next_order))
        BillingRow.objects.create(block=block, values=values, order=next_order)
    return redirect('project_detail', pk=block.subsplit.section.project.pk)


def delete_billing_row(request, row_id):
    row = get_object_or_404(BillingRow, pk=row_id, block__subsplit__section__project__organization=request.org)
    project_pk = row.block.subsplit.section.project.pk
    if request.method == 'POST':
        row.delete()
    return redirect('project_detail', pk=project_pk)
