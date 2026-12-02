from django.contrib import admin
from .models import Project, Phase, Section, SubSplit, BillingBlock, BillingRow, Document, ActivityLog


class PhaseInline(admin.TabularInline):
    model = Phase
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'organization', 'customer_name', 'estimation_type', 'total_budget', 'is_active', 'created_at')
    list_filter = ('organization', 'estimation_type', 'is_active')
    search_fields = ('name', 'customer_name', 'location')
    readonly_fields = ('total_budget',)
    inlines = [PhaseInline]


class SectionInline(admin.TabularInline):
    model = Section
    extra = 0


@admin.register(Phase)
class PhaseAdmin(admin.ModelAdmin):
    list_display = ('name', 'project', 'percent', 'amount', 'spent', 'order')
    list_filter = ('project__organization',)
    search_fields = ('name', 'project__name')
    inlines = [SectionInline]


class SubSplitInline(admin.TabularInline):
    model = SubSplit
    extra = 0


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'phase', 'percent', 'amount', 'spent', 'order')
    list_filter = ('phase__project__organization',)
    search_fields = ('name', 'phase__project__name')
    inlines = [SubSplitInline]


class BillingBlockInline(admin.TabularInline):
    model = BillingBlock
    extra = 0


@admin.register(SubSplit)
class SubSplitAdmin(admin.ModelAdmin):
    list_display = ('name', 'section', 'percent', 'amount', 'spent', 'order')
    list_filter = ('section__phase__project__organization',)
    search_fields = ('name', 'section__name')
    inlines = [BillingBlockInline]


class BillingRowInline(admin.TabularInline):
    model = BillingRow
    extra = 0


@admin.register(BillingBlock)
class BillingBlockAdmin(admin.ModelAdmin):
    list_display = ('subsplit', 'block_type', 'template_name', 'total', 'order')
    list_filter = ('block_type', 'subsplit__section__phase__project__organization')
    inlines = [BillingRowInline]


@admin.register(BillingRow)
class BillingRowAdmin(admin.ModelAdmin):
    list_display = ('block', 'order', 'created_at')
    list_filter = ('block__subsplit__section__phase__project__organization',)


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('original_filename', 'project', 'section', 'uploaded_by', 'uploaded_at')
    list_filter = ('project__organization', 'project')
    search_fields = ('original_filename', 'project__name', 'section__name')


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('description', 'project', 'section', 'actor', 'action', 'created_at')
    list_filter = ('project__organization', 'action')
    search_fields = ('description', 'project__name', 'section__name')
