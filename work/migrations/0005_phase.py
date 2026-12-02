from decimal import Decimal

import django.db.models.deletion
from django.db import migrations, models


def create_phase_per_project(apps, schema_editor):
    Project = apps.get_model('work', 'Project')
    Phase = apps.get_model('work', 'Phase')
    Section = apps.get_model('work', 'Section')
    for project in Project.objects.all():
        phase = Phase.objects.create(project=project, name='G1', percent=Decimal('100'), order=0)
        Section.objects.filter(project=project).update(phase=phase)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('work', '0004_alter_project_customer_mobile'),
    ]

    operations = [
        migrations.CreateModel(
            name='Phase',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=50)),
                ('percent', models.DecimalField(decimal_places=2, default=Decimal('100'), help_text='% of project total budget', max_digits=5)),
                ('order', models.PositiveIntegerField(default=0)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='phases', to='work.project')),
            ],
            options={
                'ordering': ['order', 'id'],
            },
        ),
        migrations.AddField(
            model_name='section',
            name='phase',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='sections', to='work.phase'),
        ),
        migrations.RunPython(create_phase_per_project, noop_reverse),
        migrations.AlterField(
            model_name='section',
            name='phase',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sections', to='work.phase'),
        ),
        migrations.AlterField(
            model_name='section',
            name='percent',
            field=models.DecimalField(decimal_places=2, help_text="% of phase's budget", max_digits=5),
        ),
        migrations.RemoveField(
            model_name='section',
            name='project',
        ),
    ]
