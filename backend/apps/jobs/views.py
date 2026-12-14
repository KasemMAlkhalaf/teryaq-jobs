from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.notifications.models import notify
from apps.profiles.models import Company, CompanyMember, Profile

from .models import Application, Job, SavedJob
from .serializers import ApplicationSerializer, CompanyApplicationSerializer, JobListSerializer, JobSerializer

MAX_ALERTS = 300


def job_queryset():
    return Job.objects.select_related('company', 'category', 'city__governorate').prefetch_related('skills')


def is_member(user, company_id):
    return bool(user) and CompanyMember.objects.filter(company_id=company_id, user=user).exists()


def alert_matching_seekers(job):
    """Tell people who are looking for work in this field (and this
    governorate, unless the job is remote) that it was published."""
    qs = Profile.objects.filter(open_to_work=True, user__is_active=True, categories=job.category).exclude(
        user__company_memberships__company=job.company)
    if job.workplace != Job.Workplace.REMOTE and job.city_id:
        qs = qs.filter(city__governorate_id=job.city.governorate_id)
    for p in qs.select_related('user').distinct()[:MAX_ALERTS]:
        notify(p.user, 'job_alert', f'وظيفة جديدة بمجالك: {job.title}', job.company.name, ('job', job.id))


def publish_job(job):
    """Open a job; the first time, alert matching seekers."""
    first_time = job.published_at is None
    job.status = Job.Status.OPEN
    job.published_at = job.published_at or timezone.now()
    job.save(update_fields=['status', 'published_at', 'updated_at'])
    if first_time:
        alert_matching_seekers(job)


def notify_status_change(app):
    """Tell the applicant their application moved."""
    body = app.message or app.job.company.name
    if app.status == Application.Status.INTERVIEW and app.interview_at:
        body = f'موعد المقابلة: {timezone.localtime(app.interview_at):%Y-%m-%d %H:%M}'
    notify(app.applicant, 'application_status',
           f'{app.get_status_display()}: {app.job.title}', body, ('application', app.id))


class JobViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                 mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Jobs. Anyone browses open jobs; company members post and manage them;
    signed-in people apply and save.

    List filters: q, category, city, governorate, type, workplace, level,
    company, salary_min (jobs paying at least this much), currency."""

    http_method_names = ['get', 'post', 'patch', 'delete']

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        return JobListSerializer if self.action in ('list', 'saved', 'manage', 'recommended') else JobSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        user = self.request.user
        if user:
            ctx['saved_ids'] = set(SavedJob.objects.filter(user=user).values_list('job_id', flat=True))
            ctx['my_applications'] = {a.job_id: a for a in Application.objects.filter(applicant=user)}
        return ctx

    def get_queryset(self):
        if self.action != 'list':
            return job_queryset()
        qs = job_queryset().filter(id__in=Job.visible().values('id'))
        p = self.request.query_params
        if p.get('q'):
            q = p['q'].strip()
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(company__name__icontains=q)
                           | Q(skills__name__icontains=q)).distinct()
        for param, field in (('category', 'category_id'), ('city', 'city_id'),
                             ('governorate', 'city__governorate_id'), ('company', 'company_id'),
                             ('type', 'employment_type'), ('workplace', 'workplace'), ('level', 'level'),
                             ('currency', 'currency')):
            if p.get(param):
                qs = qs.filter(**{field: p[param]})
        if p.get('salary_min', '').isdigit():
            qs = qs.filter(Q(salary_max__gte=int(p['salary_min'])) | Q(salary_max__isnull=True,
                                                                        salary_min__gte=int(p['salary_min'])))
        return qs

    def retrieve(self, request, *args, **kwargs):
        job = self.get_object()
        member = is_member(request.user, job.company_id)
        if job.status != Job.Status.OPEN and not member:
            return Response({'detail': 'الوظيفة مو موجودة.'}, status=status.HTTP_404_NOT_FOUND)
        if not member:
            Job.objects.filter(pk=job.pk).update(views=F('views') + 1)
        data = self.get_serializer(job).data
        if member:
            data['applications_count'] = job.applications.exclude(status=Application.Status.WITHDRAWN).count()
        return Response(data)

    def _member_job(self, pk):
        job = get_object_or_404(job_queryset(), pk=pk)
        if not is_member(self.request.user, job.company_id):
            raise PermissionDenied('هالوظيفة لشركة إنت مو من فريقها.')
        return job

    def perform_create(self, serializer):
        job = serializer.save()
        if self.request.data.get('publish') in (True, 'true', '1', 1):
            self._publish(job)

    def update(self, request, *args, **kwargs):
        self._member_job(kwargs['pk'])
        return super().update(request, *args, **kwargs)

    def destroy(self, request, pk=None):
        """Only a draft nobody applied to can be deleted; otherwise close it."""
        job = self._member_job(pk)
        if job.status != Job.Status.DRAFT or job.applications.exists():
            return Response({'detail': 'بتقدر تحذف المسودات بس. سكّر الوظيفة بدل الحذف.'},
                            status=status.HTTP_400_BAD_REQUEST)
        job.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _publish(self, job):
        publish_job(job)

    @action(detail=True, methods=['post'])
    def publish(self, request, pk=None):
        job = self._member_job(pk)
        if job.deadline and job.deadline < timezone.localdate():
            return Response({'deadline': ['آخر موعد للتقديم فات، غيّره قبل النشر.']}, status=status.HTTP_400_BAD_REQUEST)
        self._publish(job)
        return Response(JobSerializer(job, context=self.get_serializer_context()).data)

    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        job = self._member_job(pk)
        job.status = Job.Status.CLOSED
        job.save(update_fields=['status', 'updated_at'])
        return Response(JobSerializer(job, context=self.get_serializer_context()).data)

    @action(detail=False, methods=['get'])
    def manage(self, request):
        """All jobs of a company I belong to, any status, with applicant counts: ?company=ID."""
        company = get_object_or_404(Company, pk=request.query_params.get('company') or 0, is_active=True)
        if company.member(request.user) is None:
            raise PermissionDenied('إنت مو من فريق هالشركة.')
        qs = job_queryset().filter(company=company).annotate(
            applications_count=Count('applications', filter=~Q(applications__status=Application.Status.WITHDRAWN)),
            new_count=Count('applications', filter=Q(applications__status=Application.Status.NEW)),
        ).order_by('-created_at')
        page = self.paginate_queryset(qs)
        data = self.get_serializer(page, many=True).data
        for row, job in zip(data, page):
            row['applications_count'], row['new_count'] = job.applications_count, job.new_count
        return self.get_paginated_response(data)

    @action(detail=False, methods=['get'])
    def recommended(self, request):
        """Open jobs that match my fields, skills and governorate, best first."""
        profile = Profile.objects.filter(user=request.user).first()
        qs = job_queryset().filter(id__in=Job.visible().values('id')).exclude(
            applications__applicant=request.user).exclude(company__members__user=request.user)
        if profile is None:
            profile = Profile.objects.create(user=request.user)
        cats = set(profile.categories.filter(kind='job').values_list('id', flat=True))
        skills = set(profile.skills.values_list('id', flat=True))
        gov = profile.city.governorate_id if profile.city_id else None
        candidates = qs.filter(Q(category_id__in=cats) | Q(skills__id__in=skills)).distinct()[:300]

        def score(job):
            s = 3 * (job.category_id in cats) + len(skills & {k.id for k in job.skills.all()})
            if job.workplace == Job.Workplace.REMOTE or (gov and job.city_id and job.city.governorate_id == gov):
                s += 2
            return s

        ranked = sorted(candidates, key=lambda j: (score(j), j.published_at), reverse=True)
        page = self.paginate_queryset(ranked)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=['post'])
    def apply(self, request, pk=None):
        job = get_object_or_404(job_queryset(), pk=pk)
        if not job.is_accepting:
            return Response({'detail': 'هالوظيفة ما عاد تستقبل طلبات.'}, status=status.HTTP_400_BAD_REQUEST)
        if is_member(request.user, job.company_id):
            return Response({'detail': 'ما بتقدر تقدّم على وظيفة بشركتك.'}, status=status.HTTP_400_BAD_REQUEST)
        profile = Profile.objects.filter(user=request.user).first()
        if profile is None or not profile.headline:
            return Response({'detail': 'كمّل ملفك الشخصي (المسمى عالأقل) قبل ما تقدّم.', 'code': 'profile_incomplete'},
                            status=status.HTTP_400_BAD_REQUEST)
        cover = str(request.data.get('cover_letter', ''))[:3000]
        old = Application.objects.filter(job=job, applicant=request.user).first()
        if old and old.status != Application.Status.WITHDRAWN:
            return Response({'detail': 'قدّمت على هالوظيفة من قبل.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with transaction.atomic():
                if old:  # re-applying after withdrawing
                    old.status, old.cover_letter = Application.Status.NEW, cover
                    old.message, old.interview_at, old.status_changed_at = '', None, timezone.now()
                    old.save()
                    app = old
                else:
                    app = Application.objects.create(job=job, applicant=request.user, cover_letter=cover)
        except IntegrityError:
            return Response({'detail': 'قدّمت على هالوظيفة من قبل.'}, status=status.HTTP_400_BAD_REQUEST)
        for m in job.company.members.select_related('user'):
            notify(m.user, 'new_application', f'طلب جديد على {job.title}', request.user.name, ('application', app.id))
        return Response(ApplicationSerializer(app, context={'request': request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post', 'delete'])
    def save(self, request, pk=None):
        job = get_object_or_404(Job, pk=pk)
        if request.method == 'DELETE':
            SavedJob.objects.filter(user=request.user, job=job).delete()
            return Response({'saved': False})
        if SavedJob.objects.filter(user=request.user).count() >= 200:
            return Response({'detail': 'وصلت للحد الأقصى من الوظائف المحفوظة.'}, status=status.HTTP_400_BAD_REQUEST)
        SavedJob.objects.get_or_create(user=request.user, job=job)
        return Response({'saved': True})

    @action(detail=False, methods=['get'])
    def saved(self, request):
        qs = job_queryset().filter(id__in=SavedJob.objects.filter(user=request.user).values('job_id'))
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=['get'])
    def applications(self, request, pk=None):
        """Applicants of one job (company members): ?status= to filter."""
        job = self._member_job(pk)
        qs = job.applications.select_related('job__company', 'applicant__profile__city__governorate')
        if request.query_params.get('status'):
            qs = qs.filter(status=request.query_params['status'])
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(
            CompanyApplicationSerializer(page, many=True, context={'request': request}).data)


class ApplicationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                         viewsets.GenericViewSet):
    """GET /applications: mine. GET one: mine or my company's. PATCH (company):
    status, interview_at, message, company_note. POST withdraw (applicant)."""

    http_method_names = ['get', 'post', 'patch']

    def get_queryset(self):
        base = Application.objects.select_related('job__company', 'applicant__profile__city__governorate')
        if self.action == 'list':
            return base.filter(applicant=self.request.user)
        return base.filter(Q(applicant=self.request.user) | Q(job__company__members__user=self.request.user)).distinct()

    def _is_company_side(self, app):
        return is_member(self.request.user, app.job.company_id)

    def retrieve(self, request, pk=None):
        app = self.get_object()
        cls = CompanyApplicationSerializer if self._is_company_side(app) else ApplicationSerializer
        return Response(cls(app, context={'request': request}).data)

    def list(self, request):
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(ApplicationSerializer(page, many=True, context={'request': request}).data)

    def partial_update(self, request, pk=None):
        app = self.get_object()
        if not self._is_company_side(app):
            raise PermissionDenied('فريق الشركة بس بيغيّر حالة الطلب.')
        s = CompanyApplicationSerializer(app, data=request.data, partial=True, context={'request': request})
        s.is_valid(raise_exception=True)
        old_status = app.status
        if 'status' in s.validated_data and s.validated_data['status'] != old_status:
            s.validated_data['status_changed_at'] = timezone.now()
        app = s.save()
        if app.status != old_status:
            notify_status_change(app)
        return Response(CompanyApplicationSerializer(app, context={'request': request}).data)

    def update(self, request, *args, **kwargs):
        if not kwargs.get('partial'):
            return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=['post'])
    def withdraw(self, request, pk=None):
        app = self.get_object()
        if app.applicant_id != request.user.id:
            raise PermissionDenied('هاد مو طلبك.')
        if app.status in Application.FINAL:
            raise serializers.ValidationError({'detail': 'ما بتقدر تسحب طلب خلصت حالتو.'})
        app.status, app.status_changed_at = Application.Status.WITHDRAWN, timezone.now()
        app.save(update_fields=['status', 'status_changed_at'])
        return Response(ApplicationSerializer(app, context={'request': request}).data)
