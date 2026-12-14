from django.contrib import admin

from .models import Application, Job


class ApplicationInline(admin.TabularInline):
    model = Application
    extra = 0
    fields = ('applicant', 'status', 'created_at')
    readonly_fields = ('created_at',)
    raw_id_fields = ('applicant',)


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ('title', 'company', 'category', 'city', 'employment_type', 'status', 'published_at', 'views')
    list_filter = ('status', 'employment_type', 'workplace', 'level', 'category', 'city__governorate')
    search_fields = ('title', 'company__name')
    raw_id_fields = ('company', 'posted_by')
    autocomplete_fields = ('skills',)
    inlines = [ApplicationInline]
    actions = ['close_jobs']

    @admin.action(description='تسكير الوظائف المحددة')
    def close_jobs(self, request, queryset):
        queryset.update(status=Job.Status.CLOSED)


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'job', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('applicant__name', 'applicant__phone', 'job__title')
    raw_id_fields = ('job', 'applicant')
