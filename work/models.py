from decimal import Decimal, InvalidOperation

from django.db import models

from accounts.models import Organization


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
    customer_mobile = models.CharField(max_length=20, blank=True, help_text='Used for future SMS notifications')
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
    def work_allocated(self):
        return sum((s.amount for s in self.sections.all()), Decimal('0'))

    @property
    def work_spent(self):
        return sum((s.spent for s in self.sections.all()), Decimal('0'))

    @property
    def work_remaining(self):
        return self.total_budget - self.work_spent


class Section(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='sections')
    name = models.CharField(max_length=200)
    percent = models.DecimalField(max_digits=5, decimal_places=2, help_text='% of project total budget')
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
        return sum((s.spent for s in self.subsplits.all()), Decimal('0'))

    @property
    def is_over_budget(self):
        return self.spent > self.amount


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


class BillingRow(models.Model):
    block = models.ForeignKey(BillingBlock, on_delete=models.CASCADE, related_name='rows')
    values = models.JSONField(default=dict, help_text='{column_name: value}')
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'Row {self.order} in {self.block}'
