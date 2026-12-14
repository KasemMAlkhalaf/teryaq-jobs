from django.contrib import admin

from .models import Category, City, Governorate, Skill


class CityInline(admin.TabularInline):
    model = City
    extra = 0


@admin.register(Governorate)
class GovernorateAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'order')
    inlines = [CityInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'slug', 'icon', 'order', 'is_active')
    list_filter = ('kind', 'is_active')
    list_editable = ('order', 'is_active')
    search_fields = ('name', 'slug')


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_approved')
    list_filter = ('is_approved',)
    list_editable = ('is_approved',)
    search_fields = ('name',)
