from django.contrib import admin

from .models import Company, CompanyMember, Education, Experience, Profile


class ExperienceInline(admin.StackedInline):
    model = Experience
    extra = 0


class EducationInline(admin.TabularInline):
    model = Education
    extra = 0


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'headline', 'city', 'open_to_work', 'is_tradesperson', 'is_freelancer', 'updated_at')
    list_filter = ('open_to_work', 'is_tradesperson', 'is_freelancer', 'city__governorate')
    search_fields = ('user__name', 'user__phone', 'headline')
    autocomplete_fields = ('skills',)
    filter_horizontal = ('categories',)
    raw_id_fields = ('user',)
    inlines = [ExperienceInline, EducationInline]


class MemberInline(admin.TabularInline):
    model = CompanyMember
    extra = 0
    raw_id_fields = ('user',)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'city', 'size', 'is_verified', 'is_active', 'created_at')
    list_filter = ('is_verified', 'is_active', 'category', 'city__governorate')
    list_editable = ('is_verified',)
    search_fields = ('name', 'phone')
    raw_id_fields = ('created_by',)
    inlines = [MemberInline]
    actions = ['verify', 'unverify']

    @admin.action(description='توثيق الشركات المحددة')
    def verify(self, request, queryset):
        queryset.update(is_verified=True)

    @admin.action(description='إلغاء توثيق الشركات المحددة')
    def unverify(self, request, queryset):
        queryset.update(is_verified=False)
