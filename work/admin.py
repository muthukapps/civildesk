from django.contrib import admin
from .models import Project, Section, SubSplit, BillingBlock, BillingRow


class SectionInline(admin.TabularInline):
    model = Section
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'organization', 'customer_name', 'estimation_type', 'total_budget', 'is_active', 'created_at')
    list_filter = ('organization', 'estimation_type', 'is_active')
    search_fields = ('name', 'customer_name', 'location')
    readonly_fields = ('total_budget',)
    inlines = [SectionInline]


class SubSplitInline(admin.TabularInline):
    model = SubSplit
    extra = 0


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'project', 'percent', 'amount', 'spent', 'order')
    list_filter = ('project__organization',)
    search_fields = ('name', 'project__name')
    inlines = [SubSplitInline]


class BillingBlockInline(admin.TabularInline):
    model = BillingBlock
    extra = 0


@admin.register(SubSplit)
class SubSplitAdmin(admin.ModelAdmin):
    list_display = ('name', 'section', 'percent', 'amount', 'spent', 'order')
    list_filter = ('section__project__organization',)
    search_fields = ('name', 'section__name')
    inlines = [BillingBlockInline]


class BillingRowInline(admin.TabularInline):
    model = BillingRow
    extra = 0


@admin.register(BillingBlock)
class BillingBlockAdmin(admin.ModelAdmin):
    list_display = ('subsplit', 'block_type', 'template_name', 'total', 'order')
    list_filter = ('block_type', 'subsplit__section__project__organization')
    inlines = [BillingRowInline]


@admin.register(BillingRow)
class BillingRowAdmin(admin.ModelAdmin):
    list_display = ('block', 'order', 'created_at')
    list_filter = ('block__subsplit__section__project__organization',)
