from decimal import Decimal, InvalidOperation

from django.db import models

from accounts.models import Organization


def to_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        return Decimal('0')


class Project(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='projects')
    name = models.CharField(max_length=200)
    customer_name = models.CharField(max_length=200, blank=True)
    total_budget = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name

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
