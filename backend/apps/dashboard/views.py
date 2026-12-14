"""Web dashboards: one for company teams (jobs, applicants, team) and one
for Teryaq staff (verify companies, approve skills, settle disputes, pay
out freelancers). Plain Django pages with session sign-in; the mobile app
keeps using the token API."""
from datetime import timedelta
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.catalog.models import Skill
from apps.freelance import escrow
from apps.freelance.models import Milestone, Payout, Project
from apps.jobs.models import Application, Job
from apps.jobs.views import notify_status_change, publish_job
from apps.notifications.models import notify
from apps.profiles.models import Company, CompanyMember, Profile
from apps.trades.models import ServiceRequest

from .forms import ApplicationStatusForm, CompanyForm, JobForm, LoginForm, MemberForm, PayoutForm

LOGIN_LIMIT = 10  # failed sign-ins per IP per 10 minutes


def signed_in(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{settings.LOGIN_URL}?next={request.path}")
        return view(request, *args, **kwargs)
    return wrapper


def staff_only(view):
    @wraps(view)
    @signed_in
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            raise Http404
        return view(request, *args, **kwargs)
    return wrapper


def membership(request, company_id, owner=False):
    m = (CompanyMember.objects.select_related('company')
         .filter(company_id=company_id, user=request.user, company__is_active=True).first())
    if not m or (owner and m.role != CompanyMember.Role.OWNER):
        raise Http404
    return m


def page_of(request, qs, size=25):
    return Paginator(qs, size).get_page(request.GET.get('page'))


# ---------------------------------------------------------------- sign in

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dash:home')
    ip = request.META.get('REMOTE_ADDR', '')
    key = f'dash-login-{ip}'
    form = LoginForm(request.POST or None)
    if request.method == 'POST':
        if cache.get(key, 0) >= LOGIN_LIMIT:
            form.add_error(None, 'محاولات كتير. جرّب بعد شوي.')
        elif form.is_valid():
            user = authenticate(request, username=form.cleaned_data['phone'],
                                password=form.cleaned_data['password'])
            if user and user.is_active:
                cache.delete(key)
                login(request, user)
                nxt = request.GET.get('next', '')
                return redirect(nxt if nxt.startswith('/dash/') else 'dash:home')
            cache.set(key, cache.get(key, 0) + 1, 600)
            form.add_error(None, 'الرقم أو كلمة السر غلط.')
    return render(request, 'dashboard/login.html', {'form': form, 'demo': settings.JOBS_DEMO})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('dash:login')


@signed_in
def home(request):
    memberships = (CompanyMember.objects.filter(user=request.user, company__is_active=True)
                   .select_related('company__city').order_by('company__name'))
    if len(memberships) == 1 and not request.user.is_staff and not request.GET.get('all'):
        return redirect('dash:company', memberships[0].company_id)
    return render(request, 'dashboard/home.html', {'memberships': memberships})


# ---------------------------------------------------------------- company

@signed_in
def company_new(request):
    if CompanyMember.objects.filter(user=request.user, role=CompanyMember.Role.OWNER).count() >= 10:
        messages.error(request, 'ما بتقدر تملك أكتر من 10 شركات.')
        return redirect('dash:home')
    form = CompanyForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            company = form.save(commit=False)
            company.created_by = request.user
            company.save()
            CompanyMember.objects.create(company=company, user=request.user, role=CompanyMember.Role.OWNER)
        messages.success(request, 'انضافت الشركة. فريق ترياق رح يراجعها ليوثّقها.')
        return redirect('dash:company', company.id)
    return render(request, 'dashboard/company_form.html', {'form': form, 'new': True})


@signed_in
def company_edit(request, cid):
    m = membership(request, cid, owner=True)
    form = CompanyForm(request.POST or None, request.FILES or None, instance=m.company)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'انحفظت معلومات الشركة.')
        return redirect('dash:company', cid)
    return render(request, 'dashboard/company_form.html', {'form': form, 'm': m, 'company': m.company, 'tab': 'edit'})


@signed_in
def company(request, cid):
    m = membership(request, cid)
    c = m.company
    status = request.GET.get('status', '')
    jobs = (c.jobs.select_related('city', 'category')
            .annotate(apps=Count('applications', filter=~Q(applications__status=Application.Status.WITHDRAWN)),
                      new_apps=Count('applications', filter=Q(applications__status=Application.Status.NEW)))
            .order_by('-created_at'))
    if status in Job.Status.values:
        jobs = jobs.filter(status=status)
    apps = Application.objects.filter(job__company=c)
    stats = {
        'open': c.jobs.filter(status=Job.Status.OPEN).count(),
        'apps': apps.exclude(status=Application.Status.WITHDRAWN).count(),
        'new': apps.filter(status=Application.Status.NEW).count(),
        'interview': apps.filter(status=Application.Status.INTERVIEW).count(),
        'hired': apps.filter(status=Application.Status.HIRED).count(),
        'views': c.jobs.aggregate(v=Sum('views'))['v'] or 0,
    }
    recent = apps.select_related('job', 'applicant__profile').order_by('-created_at')[:8]
    return render(request, 'dashboard/company.html', {
        'm': m, 'company': c, 'jobs': page_of(request, jobs), 'stats': stats, 'recent': recent,
        'status': status, 'statuses': Job.Status.choices, 'tab': 'jobs',
    })


def _member_job(request, cid, jid):
    m = membership(request, cid)
    return m, get_object_or_404(Job, pk=jid, company_id=cid)


@signed_in
def job_form(request, cid, jid=None):
    m = membership(request, cid)
    job = get_object_or_404(Job, pk=jid, company_id=cid) if jid else Job(company=m.company)
    form = JobForm(request.POST or None, instance=job)
    if request.method == 'POST' and form.is_valid():
        publish = 'publish' in request.POST
        if publish and form.cleaned_data.get('deadline') and form.cleaned_data['deadline'] < timezone.localdate():
            form.add_error('deadline', 'آخر موعد للتقديم فات.')
        else:
            with transaction.atomic():
                job = form.save(commit=False)
                if not job.pk:
                    job.posted_by = request.user
                job.save()
                job.skills.set(form.skill_objects())
            if publish and job.status != Job.Status.OPEN:
                publish_job(job)
                messages.success(request, 'انحفظت الوظيفة وانشرت.')
            else:
                messages.success(request, 'انحفظت الوظيفة.')
            return redirect('dash:applicants', cid, job.id)
    return render(request, 'dashboard/job_form.html', {'form': form, 'm': m, 'company': m.company, 'job': job,
                                                       'tab': 'jobs'})


@require_POST
@signed_in
def job_action(request, cid, jid, what):
    m, job = _member_job(request, cid, jid)
    if what == 'publish':
        if job.deadline and job.deadline < timezone.localdate():
            messages.error(request, 'آخر موعد للتقديم فات، غيّره قبل النشر.')
        else:
            publish_job(job)
            messages.success(request, f'انشرت "{job.title}".')
    elif what == 'close':
        job.status = Job.Status.CLOSED
        job.save(update_fields=['status', 'updated_at'])
        messages.success(request, f'تسكّرت "{job.title}".')
    elif what == 'delete':
        if job.status != Job.Status.DRAFT or job.applications.exists():
            messages.error(request, 'بتقدر تحذف المسودات بس. سكّر الوظيفة بدل الحذف.')
        else:
            job.delete()
            messages.success(request, 'انحذفت المسودة.')
            return redirect('dash:company', cid)
    else:
        raise Http404
    back = request.POST.get('back', '')
    return redirect(back) if back.startswith('/dash/') else redirect('dash:company', cid)


@signed_in
def applicants(request, cid, jid):
    m, job = _member_job(request, cid, jid)
    status = request.GET.get('status', '')
    qs = job.applications.select_related('applicant__profile__city').order_by('-created_at')
    counts = dict(job.applications.values_list('status').annotate(n=Count('id')))
    if status in Application.Status.values:
        qs = qs.filter(status=status)
    statuses = [(v, label, counts.get(v, 0)) for v, label in Application.Status.choices]
    return render(request, 'dashboard/applicants.html', {
        'm': m, 'company': m.company, 'job': job, 'apps': page_of(request, qs), 'status': status,
        'statuses': statuses, 'total': sum(counts.values()), 'tab': 'jobs',
    })


@signed_in
def application(request, cid, aid):
    m = membership(request, cid)
    app = get_object_or_404(Application.objects.select_related('job', 'applicant'), pk=aid, job__company_id=cid)
    profile = Profile.objects.filter(user=app.applicant).select_related('city__governorate').first()
    old_status = app.status
    form = ApplicationStatusForm(request.POST or None, instance=app)
    if request.method == 'POST' and form.is_valid():
        app = form.save(commit=False)
        if app.status != old_status:
            app.status_changed_at = timezone.now()
        app.save()
        if app.status != old_status:
            notify_status_change(app)
            messages.success(request, f'صارت الحالة "{app.get_status_display()}" ووصل إشعار للمتقدّم.')
        else:
            messages.success(request, 'انحفظ.')
        return redirect('dash:application', cid, app.id)
    return render(request, 'dashboard/application.html', {
        'm': m, 'company': m.company, 'app': app, 'job': app.job, 'profile': profile, 'form': form,
        'experiences': profile.experiences.select_related('city').order_by('-start_date') if profile else [],
        'educations': profile.educations.order_by('-start_year') if profile else [],
        'skills': profile.skills.all() if profile else [], 'tab': 'jobs',
    })


@signed_in
def team(request, cid):
    m = membership(request, cid)
    form = MemberForm(request.POST or None)
    if request.method == 'POST':
        if m.role != CompanyMember.Role.OWNER:
            raise Http404
        if form.is_valid():
            user = User.objects.filter(phone=form.cleaned_data['phone'], is_active=True).first()
            if not user:
                form.add_error('phone', 'ما في حساب بترياق جوب بهالرقم. خلّيه يسجّل من التطبيق أول.')
            elif m.company.members.filter(user=user).exists():
                form.add_error('phone', 'هالشخص موجود بالفريق.')
            elif m.company.members.count() >= 30:
                form.add_error(None, 'الفريق وصل للحد الأقصى (30).')
            else:
                CompanyMember.objects.create(company=m.company, user=user, role=form.cleaned_data['role'])
                notify(user, 'team_added', f'انضفت لفريق {m.company.name}', '', ('company', m.company_id))
                messages.success(request, f'انضاف {user.name} للفريق.')
                return redirect('dash:team', cid)
    members = m.company.members.select_related('user').order_by('role', 'added_at')
    return render(request, 'dashboard/team.html', {'m': m, 'company': m.company, 'members': members,
                                                   'form': form, 'tab': 'team'})


@require_POST
@signed_in
def team_remove(request, cid, member_id):
    m = membership(request, cid)
    target = get_object_or_404(CompanyMember, pk=member_id, company_id=cid)
    if m.role != CompanyMember.Role.OWNER and target.user_id != request.user.id:
        raise Http404
    with transaction.atomic():
        owners = CompanyMember.objects.select_for_update().filter(company_id=cid, role=CompanyMember.Role.OWNER)
        if target.role == CompanyMember.Role.OWNER and owners.count() <= 1:
            messages.error(request, 'لازم يضل مالك واحد عالأقل للشركة.')
            return redirect('dash:team', cid)
        target.delete()
    if target.user_id == request.user.id:
        messages.success(request, f'طلعت من فريق {m.company.name}.')
        return redirect(reverse('dash:home') + '?all=1')
    messages.success(request, f'انشال {target.user.name} من الفريق.')
    return redirect('dash:team', cid)


# ---------------------------------------------------------------- staff

@staff_only
def staff_home(request):
    now = timezone.now()
    week = now - timedelta(days=7)
    payouts = Payout.objects.aggregate(
        owed=Sum('net', filter=Q(status=Payout.Status.OWED)), paid=Sum('net', filter=Q(status=Payout.Status.PAID)),
        fees=Sum('fee'))
    held = Milestone.objects.filter(
        status__in=[Milestone.Status.FUNDED, Milestone.Status.SUBMITTED, Milestone.Status.DISPUTED]
    ).aggregate(s=Sum('amount'))['s'] or 0
    stats = {
        'users': User.objects.count(),
        'users_week': User.objects.filter(date_joined__gte=week).count(),
        'seekers': Profile.objects.filter(open_to_work=True).count(),
        'pros': Profile.objects.filter(is_tradesperson=True).count(),
        'freelancers': Profile.objects.filter(is_freelancer=True).count(),
        'companies': Company.objects.filter(is_active=True).count(),
        'companies_pending': Company.objects.filter(is_active=True, is_verified=False).count(),
        'jobs_open': Job.objects.filter(status=Job.Status.OPEN).count(),
        'apps': Application.objects.count(),
        'apps_week': Application.objects.filter(created_at__gte=week).count(),
        'hired': Application.objects.filter(status=Application.Status.HIRED).count(),
        'requests_open': ServiceRequest.objects.filter(status=ServiceRequest.Status.OPEN).count(),
        'requests_done': ServiceRequest.objects.filter(status=ServiceRequest.Status.DONE).count(),
        'projects_open': Project.objects.filter(status=Project.Status.OPEN).count(),
        'projects_active': Project.objects.filter(status=Project.Status.IN_PROGRESS).count(),
        'held': held,
        'owed': payouts['owed'] or 0, 'paid': payouts['paid'] or 0, 'fees': payouts['fees'] or 0,
        'disputes': Milestone.objects.filter(status=Milestone.Status.DISPUTED).count(),
        'skills_pending': Skill.objects.filter(is_approved=False).count(),
        'payouts_owed': Payout.objects.filter(status=Payout.Status.OWED).count(),
    }
    days = []
    for i in range(13, -1, -1):
        d = timezone.localdate() - timedelta(days=i)
        days.append({'day': d, 'users': User.objects.filter(date_joined__date=d).count(),
                     'apps': Application.objects.filter(created_at__date=d).count()})
    peak = max([1] + [max(x['users'], x['apps']) for x in days])
    for x in days:
        x['u_h'], x['a_h'] = round(x['users'] * 100 / peak), round(x['apps'] * 100 / peak)
    return render(request, 'dashboard/staff/home.html', {'stats': stats, 'days': days, 'stab': 'home',
                                                         'fee_percent': settings.JOBS_FREELANCE_FEE_PERCENT})


@staff_only
def staff_companies(request):
    if request.method == 'POST':
        c = get_object_or_404(Company, pk=request.POST.get('id'))
        what = request.POST.get('what')
        if what == 'verify':
            c.is_verified = True
            for mem in c.members.filter(role=CompanyMember.Role.OWNER).select_related('user'):
                notify(mem.user, 'company_verified', f'انوثّقت {c.name}', 'صار جنب اسمها علامة التوثيق.',
                       ('company', c.id))
        elif what == 'unverify':
            c.is_verified = False
        elif what == 'suspend':
            c.is_active = False
            c.jobs.filter(status=Job.Status.OPEN).update(status=Job.Status.CLOSED)
        elif what == 'restore':
            c.is_active = True
        else:
            raise Http404
        c.save(update_fields=['is_verified', 'is_active'])
        messages.success(request, f'{c.name}: تم.')
        return redirect(request.get_full_path())
    show = request.GET.get('show', 'pending')
    qs = Company.objects.select_related('city', 'category', 'created_by').annotate(
        n_jobs=Count('jobs', distinct=True), n_members=Count('members', distinct=True))
    if show == 'pending':
        qs = qs.filter(is_verified=False, is_active=True)
    elif show == 'verified':
        qs = qs.filter(is_verified=True, is_active=True)
    elif show == 'suspended':
        qs = qs.filter(is_active=False)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(created_by__phone__icontains=q))
    return render(request, 'dashboard/staff/companies.html', {
        'companies': page_of(request, qs.order_by('-created_at')), 'show': show, 'q': q, 'stab': 'companies'})


@staff_only
def staff_skills(request):
    if request.method == 'POST':
        ids = request.POST.getlist('ids')
        if request.POST.get('what') == 'approve':
            n = Skill.objects.filter(pk__in=ids, is_approved=False).update(is_approved=True)
            messages.success(request, f'انعتمدت {n} مهارة.')
        elif request.POST.get('what') == 'delete':
            n, _ = Skill.objects.filter(pk__in=ids, is_approved=False).delete()
            messages.success(request, 'انحذفت المهارات المختارة.')
        return redirect('dash:staff_skills')
    skills = Skill.objects.filter(is_approved=False).annotate(
        uses=Count('profile', distinct=True) + Count('job', distinct=True) + Count('project', distinct=True)
    ).order_by('-uses', 'name')
    return render(request, 'dashboard/staff/skills.html', {'skills': page_of(request, skills, 100),
                                                           'stab': 'skills'})


@staff_only
def staff_disputes(request):
    if request.method == 'POST':
        m = get_object_or_404(Milestone, pk=request.POST.get('id'))
        try:
            if request.POST.get('what') == 'release':
                escrow.release(m, by_staff=True)
                messages.success(request, f'"{m.title}": صار المبلغ مستحق للمستقل.')
            elif request.POST.get('what') == 'refund':
                escrow.refund(m, 'قرار فريق ترياق بعد مراجعة الخلاف', by_staff=True)
                messages.success(request, f'"{m.title}": رجع المبلغ لصاحب المشروع.')
            else:
                raise Http404
        except escrow.EscrowError as e:
            messages.error(request, str(e))
        return redirect('dash:staff_disputes')
    qs = (Milestone.objects.filter(status=Milestone.Status.DISPUTED)
          .select_related('project__client', 'project__freelancer').order_by('submitted_at'))
    return render(request, 'dashboard/staff/disputes.html', {'milestones': qs, 'stab': 'disputes'})


@staff_only
def staff_payouts(request):
    form = PayoutForm(request.POST or None)
    if request.method == 'POST':
        with transaction.atomic():
            p = get_object_or_404(Payout.objects.select_for_update(), pk=request.POST.get('id'))
            if p.status != Payout.Status.OWED:
                messages.error(request, 'هالمستحق مدفوع من قبل.')
            elif form.is_valid():
                p.status, p.reference = Payout.Status.PAID, form.cleaned_data['reference']
                p.paid_at, p.paid_by = timezone.now(), request.user
                p.save(update_fields=['status', 'reference', 'paid_at', 'paid_by'])
                notify(p.freelancer, 'payout_paid', f'وصلك {p.net:,} ل.س على ترياق بنك',
                       f'مرجع التحويل: {p.reference}', ('project', p.milestone.project_id))
                messages.success(request, f'انسجّل دفع {p.net:,} ل.س لـ {p.freelancer.name}.')
            else:
                messages.error(request, 'اكتب مرجع التحويل من ترياق بنك.')
        return redirect(request.get_full_path())
    show = request.GET.get('show', 'owed')
    qs = Payout.objects.select_related('freelancer', 'milestone__project', 'paid_by').order_by('created_at')
    qs = qs.filter(status=Payout.Status.PAID).order_by('-paid_at') if show == 'paid' else qs.filter(
        status=Payout.Status.OWED)
    total = qs.aggregate(s=Sum('net'))['s'] or 0
    return render(request, 'dashboard/staff/payouts.html', {'payouts': page_of(request, qs), 'show': show,
                                                            'total': total, 'stab': 'payouts'})
