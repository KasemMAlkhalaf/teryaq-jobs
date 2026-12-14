from django.contrib import admin

from .models import Quote, Review, ServiceRequest


class QuoteInline(admin.TabularInline):
    model = Quote
    extra = 0
    raw_id_fields = ('pro',)


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'customer', 'pro', 'city', 'status', 'created_at')
    list_filter = ('status', 'category', 'city__governorate')
    search_fields = ('title', 'customer__name', 'customer__phone', 'pro__name')
    raw_id_fields = ('customer', 'pro', 'accepted_quote')
    inlines = [QuoteInline]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('pro', 'customer', 'rating', 'created_at')
    list_filter = ('rating',)
    search_fields = ('pro__name', 'comment')
    raw_id_fields = ('request', 'pro', 'customer')
