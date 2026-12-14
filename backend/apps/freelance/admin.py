from django.contrib import admin, messages
from django.utils import timezone

from . import escrow
from .models import FreelanceReview, Milestone, Payout, Project, Proposal


class ProposalInline(admin.TabularInline):
    model = Proposal
    extra = 0
    raw_id_fields = ('freelancer',)


class MilestoneInline(admin.TabularInline):
    model = Milestone
    extra = 0
    fields = ('title', 'amount', 'status', 'intent_id')
    readonly_fields = ('status', 'intent_id')


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'client', 'freelancer', 'category', 'budget_max', 'status', 'created_at')
    list_filter = ('status', 'category')
    search_fields = ('title', 'client__name', 'freelancer__name')
    raw_id_fields = ('client', 'freelancer', 'accepted_proposal')
    inlines = [ProposalInline, MilestoneInline]


@admin.register(Milestone)
class MilestoneAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'amount', 'status', 'dispute_reason', 'funded_at')
    list_filter = ('status',)
    search_fields = ('title', 'project__title', 'intent_id')
    raw_id_fields = ('project',)
    readonly_fields = ('status', 'intent_id', 'pay_link', 'funded_at', 'submitted_at', 'released_at', 'refunded_at')
    actions = ['resolve_release', 'resolve_refund']

    def _resolve(self, request, queryset, fn, done):
        for m in queryset:
            try:
                fn(m)
                self.message_user(request, f'{m}: {done}')
            except escrow.EscrowError as e:
                self.message_user(request, f'{m}: {e}', messages.ERROR)

    @admin.action(description='حل الخلاف: ادفع للمستقل')
    def resolve_release(self, request, queryset):
        self._resolve(request, queryset, lambda m: escrow.release(m, by_staff=True), 'صار المبلغ مستحق للمستقل')

    @admin.action(description='حل الخلاف: رجّع المبلغ لصاحب المشروع')
    def resolve_refund(self, request, queryset):
        self._resolve(request, queryset, lambda m: escrow.refund(m, 'قرار فريق ترياق', by_staff=True),
                      'رجع المبلغ')


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    list_display = ('freelancer', 'milestone', 'gross', 'fee', 'net', 'status', 'reference', 'paid_at')
    list_filter = ('status',)
    search_fields = ('freelancer__name', 'freelancer__phone', 'reference')
    readonly_fields = ('milestone', 'freelancer', 'gross', 'fee', 'net', 'paid_at', 'paid_by')

    def save_model(self, request, obj, form, change):
        if obj.status == Payout.Status.PAID and not obj.paid_at:
            obj.paid_at, obj.paid_by = timezone.now(), request.user
        super().save_model(request, obj, form, change)


@admin.register(FreelanceReview)
class FreelanceReviewAdmin(admin.ModelAdmin):
    list_display = ('freelancer', 'project', 'rating', 'created_at')
    raw_id_fields = ('project', 'freelancer')
