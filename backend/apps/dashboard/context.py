def nav(request):
    """Sidebar data for dashboard pages: my companies and, for staff, what waits."""
    if not request.path.startswith('/dash/') or not request.user.is_authenticated:
        return {}
    from apps.catalog.models import Skill
    from apps.freelance.models import Milestone, Payout
    from apps.profiles.models import Company, CompanyMember

    ctx = {'my_companies': list(CompanyMember.objects.filter(user=request.user, company__is_active=True)
                                .select_related('company').order_by('company__name'))}
    if request.user.is_staff:
        ctx['waiting'] = {
            'companies': Company.objects.filter(is_active=True, is_verified=False).count(),
            'skills': Skill.objects.filter(is_approved=False).count(),
            'disputes': Milestone.objects.filter(status=Milestone.Status.DISPUTED).count(),
            'payouts': Payout.objects.filter(status=Payout.Status.OWED).count(),
        }
    return ctx
