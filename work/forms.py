from django import forms
from .models import Project, Section, SubSplit
from .billing_templates import get_template_choices


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'customer_name', 'total_budget']


class SectionForm(forms.ModelForm):
    class Meta:
        model = Section
        fields = ['name', 'percent']


class SubSplitForm(forms.ModelForm):
    class Meta:
        model = SubSplit
        fields = ['name', 'percent']


class BillingBlockCreateForm(forms.Form):
    block_type = forms.ChoiceField(choices=[('material', 'Material'), ('worker', 'Worker')])
    template_name = forms.ChoiceField(choices=[])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Populate template choices for both types; JS narrows the visible
        # options client-side based on the selected block_type.
        all_choices = []
        for block_type in ('material', 'worker'):
            for name in get_template_choices(block_type):
                all_choices.append((name, name))
        self.fields['template_name'].choices = all_choices
