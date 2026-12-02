from decimal import Decimal, InvalidOperation

from django.core.validators import RegexValidator
from django.db import models

from accounts.models import Organization

mobile_validator = RegexValidator(r'^\d{10}$', 'Enter a valid 10-digit mobile number.')


def to_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        return Decimal('0')


class Project(models.Model):
    ESTIMATION_TYPE_CHOICES = [
        ('G1', 'G1 — Ground + 1 Floor'),
        ('G2', 'G2 — Ground + 2 Floors'),
        ('custom', 'Custom — small / special work'),
    ]
    WORK_TYPE_CHOICES = [
        ('terrace', 'Terrace'),
        ('new_room', 'New room'),
        ('rooftop', 'Rooftop'),
        ('extension', 'Extension'),
        ('renovation', 'Renovation'),
        ('other', 'Other'),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='projects')
    name = models.CharField(max_length=200)
    location = models.CharField(max_length=200, blank=True)
    customer_name = models.CharField(max_length=200, blank=True)
    customer_mobile = models.CharField(max_length=10, blank=True, validators=[mobile_validator], help_text='10-digit mobile number, used for future SMS notifications')
    estimation_type = models.CharField(max_length=10, choices=ESTIMATION_TYPE_CHOICES, default='G1')
    work_type = models.CharField(max_length=20, choices=WORK_TYPE_CHOICES, blank=True, help_text='Only relevant when estimation_type is custom')
    area_sqft = models.DecimalField(max_digits=10, decimal_places=2)
    rate_per_sqft = models.DecimalField(max_digits=10, decimal_places=2)
    notes = models.TextField(blank=True)
    total_budget = models.DecimalField(max_digits=12, decimal_places=2, help_text='area_sqft x rate_per_sqft — the source of truth all work budgets calculate from')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # total_budget is always derived, never entered directly — keeps it
        # the single source of truth regardless of entry point (form, admin, shell).
        self.total_budget = (self.area_sqft * self.rate_per_sqft).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)

    @property
    def all_sections(self):
        return [s for phase in self.phases.all() for s in phase.sections.all()]

    @property
    def work_allocated(self):
        return sum((s.amount for s in self.all_sections), Decimal('0'))

    @property
    def work_spent(self):
        return sum((s.spent for s in self.all_sections), Decimal('0'))

    @property
    def work_remaining(self):
        return self.total_budget - self.work_spent

    @property
    def is_over_allocated(self):
        """True once section % allocations plan to spend more than the total project budget — a
        planning-time warning, separate from spend-time overbudget on an individual section/sub split."""
        return self.work_allocated > self.total_budget


class Phase(models.Model):
    """
    Sits between Project and Section. A G1 (or custom) project gets exactly
    one Phase, kept invisible in the UI (sections render directly, matching
    the pre-Phase layout). A G2 project gets two — 'G1' (ground+1st floor)
    and 'G2' (the 2nd floor addition) — each shown as its own block with its
    own section/sub split tree and its own budget summary, since they're
    tracked as separate scopes of work under the same project/customer.
    """
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='phases')
    name = models.CharField(max_length=50)
    percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('100'), help_text='% of project total budget')
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.name} ({self.project.name})'

    @property
    def amount(self):
        return (self.project.total_budget * self.percent / Decimal('100')).quantize(Decimal('0.01'))

    @property
    def spent(self):
        return sum((s.spent for s in self.sections.all()), Decimal('0'))

    @property
    def is_over_budget(self):
        return self.spent > self.amount


class Section(models.Model):
    phase = models.ForeignKey(Phase, on_delete=models.CASCADE, related_name='sections')
    name = models.CharField(max_length=200)
    percent = models.DecimalField(max_digits=5, decimal_places=2, help_text="% of phase's budget")
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.name} ({self.phase.project.name})'

    @property
    def project(self):
        return self.phase.project

    @property
    def amount(self):
        return (self.phase.amount * self.percent / Decimal('100')).quantize(Decimal('0.01'))

    @property
    def spent(self):
        return sum((s.spent for s in self.subsplits.all()), Decimal('0'))

    @property
    def is_over_budget(self):
        return self.spent > self.amount

    @property
    def allocated(self):
        return sum((s.amount for s in self.subsplits.all()), Decimal('0'))

    @property
    def is_over_allocated(self):
        """True once sub split % allocations plan to spend more than this section's own
        amount — a planning-time warning, same concept as Project.is_over_allocated but
        one level down."""
        return self.allocated > self.amount


class SubSplit(models.Model):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='subsplits')
    name = models.CharField(max_length=200)
    percent = models.DecimalField(max_digits=5, decimal_places=2, help_text="% of section's amount")
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.name} ({self.section.name})'

    @property
    def amount(self):
        return (self.section.amount * self.percent / Decimal('100')).quantize(Decimal('0.01'))

    @property
    def spent(self):
        return sum((b.total for b in self.billing_blocks.all()), Decimal('0'))

    @property
    def is_over_budget(self):
        return self.spent > self.amount

    @property
    def has_material_block(self):
        return any(b.block_type == 'material' for b in self.billing_blocks.all())

    @property
    def has_worker_block(self):
        return any(b.block_type == 'worker' for b in self.billing_blocks.all())


class BillingBlock(models.Model):
    BLOCK_TYPE_CHOICES = [
        ('material', 'Material'),
        ('worker', 'Worker'),
    ]
    CALC_QTY_NAMES = ('Qty', 'Nos')

    subsplit = models.ForeignKey(SubSplit, on_delete=models.CASCADE, related_name='billing_blocks')
    block_type = models.CharField(max_length=20, choices=BLOCK_TYPE_CHOICES)
    template_name = models.CharField(max_length=100, help_text='Starting template this block was created from')
    columns = models.JSONField(help_text='Ordered list of column names — editable after creation')
    amount_column = models.CharField(max_length=100, help_text='Which column represents each row\'s ₹ amount')
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.get_block_type_display()} — {self.template_name} ({self.subsplit.name})'

    @property
    def total(self):
        return sum((to_decimal(r.values.get(self.amount_column)) for r in self.rows.all()), Decimal('0'))

    @property
    def linked_columns(self):
        """Columns that can never be removed: the amount column itself (every
        row's spend rolls up through it), plus — only when Qty/Nos, Price and
        the amount column are all present together, i.e. wireAutoCalc() in
        project_detail.html actually wires up a live total for this block —
        the Qty/Nos and Price columns feeding that calculation."""
        linked = {self.amount_column}
        qty_col = next((c for c in self.CALC_QTY_NAMES if c in self.columns), None)
        if qty_col and 'Price' in self.columns and self.amount_column in self.columns:
            linked.add(qty_col)
            linked.add('Price')
        return linked


class BillingRow(models.Model):
    block = models.ForeignKey(BillingBlock, on_delete=models.CASCADE, related_name='rows')
    values = models.JSONField(default=dict, help_text='{column_name: value}')
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'Row {self.order} in {self.block}'


class ActivityLog(models.Model):
    """
    One row per mutating action on a project's work tree — phase/section/sub
    split/billing block/column/row add, edit (old→new), delete. No direct
    `organization` FK (same precedent as Document): org isolation always goes
    through `project`, which is itself org-filtered at the query root.
    """
    ACTION_CHOICES = [
        ('add', 'Added'),
        ('edit', 'Edited'),
        ('delete', 'Deleted'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='activity_logs')
    section = models.ForeignKey(
        Section, on_delete=models.SET_NULL, null=True, blank=True, related_name='activity_logs',
        help_text='Blank = project/phase-level action, not tied to one section',
    )
    actor = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    description = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.description


class Document(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='documents')
    section = models.ForeignKey(
        Section, on_delete=models.CASCADE, related_name='documents',
        null=True, blank=True, help_text='Blank = project-level document, not tied to a section',
    )
    file = models.FileField(upload_to='documents/%Y/%m/')
    original_filename = models.CharField(max_length=255, blank=True)
    uploaded_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.original_filename or self.file.name

    def save(self, *args, **kwargs):
        if not self.original_filename and self.file:
            self.original_filename = self.file.name
        super().save(*args, **kwargs)
