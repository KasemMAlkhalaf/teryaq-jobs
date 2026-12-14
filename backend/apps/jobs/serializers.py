from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.catalog.models import Category, City, Skill
from apps.profiles.models import Company
from apps.profiles.serializers import SkillNamesField, category_json, city_json, image_url

from .models import Application, Job


def company_brief(company, request):
    return {'id': company.id, 'name': company.name, 'logo': image_url(request, company.logo),
            'is_verified': company.is_verified}


class JobSerializer(serializers.ModelSerializer):
    company_id = serializers.PrimaryKeyRelatedField(source='company', queryset=Company.objects.filter(is_active=True))
    company = serializers.SerializerMethodField()
    category_id = serializers.PrimaryKeyRelatedField(
        source='category', queryset=Category.objects.filter(kind=Category.JOB, is_active=True))
    category = serializers.SerializerMethodField()
    city_id = serializers.PrimaryKeyRelatedField(
        source='city', queryset=City.objects.select_related('governorate'), allow_null=True, required=False)
    city = serializers.SerializerMethodField()
    skills = SkillNamesField(child=serializers.CharField(max_length=60), required=False, max_length=20)
    employment_type_label = serializers.CharField(source='get_employment_type_display', read_only=True)
    workplace_label = serializers.CharField(source='get_workplace_display', read_only=True)
    level_label = serializers.CharField(source='get_level_display', read_only=True)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    is_accepting = serializers.BooleanField(read_only=True)
    is_saved = serializers.SerializerMethodField()
    my_application = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            'id', 'company_id', 'company', 'title', 'category_id', 'category', 'city_id', 'city',
            'description', 'requirements', 'employment_type', 'employment_type_label',
            'workplace', 'workplace_label', 'level', 'level_label',
            'salary_min', 'salary_max', 'currency', 'skills', 'deadline',
            'status', 'status_label', 'published_at', 'is_accepting', 'views', 'created_at',
            'is_saved', 'my_application',
        ]
        read_only_fields = ['status', 'published_at', 'views', 'created_at']

    def _user(self):
        request = self.context.get('request')
        return request.user if request and request.user else None

    def get_company(self, obj):
        return company_brief(obj.company, self.context.get('request'))

    def get_category(self, obj):
        return category_json(obj.category)

    def get_city(self, obj):
        return city_json(obj.city)

    def get_is_saved(self, obj):
        saved = self.context.get('saved_ids')
        return obj.id in saved if saved is not None else False

    def get_my_application(self, obj):
        mine = self.context.get('my_applications') or {}
        app = mine.get(obj.id)
        return {'id': app.id, 'status': app.status, 'status_label': app.get_status_display()} if app else None

    def validate_company_id(self, company):
        user = self._user()
        if self.instance is not None and company != self.instance.company:
            raise serializers.ValidationError('ما بتقدر تنقل الوظيفة لشركة تانية.')
        if company.member(user) is None:
            raise serializers.ValidationError('إنت مو من فريق هالشركة.')
        return company

    def validate_deadline(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError('آخر موعد لازم يكون بالمستقبل.')
        return value

    def validate(self, attrs):
        lo = attrs.get('salary_min', getattr(self.instance, 'salary_min', None))
        hi = attrs.get('salary_max', getattr(self.instance, 'salary_max', None))
        if lo and hi and hi < lo:
            raise serializers.ValidationError({'salary_max': ['الحد الأعلى للراتب أقل من الأدنى.']})
        return attrs

    def _set_skills(self, job, names):
        if names is not None:
            job.skills.set({s.id: s for s in (Skill.from_name(n) for n in names) if s}.values())

    @transaction.atomic
    def create(self, validated_data):
        names = validated_data.pop('skills', None)
        job = Job.objects.create(posted_by=self._user(), **validated_data)
        self._set_skills(job, names)
        return job

    @transaction.atomic
    def update(self, instance, validated_data):
        names = validated_data.pop('skills', None)
        instance = super().update(instance, validated_data)
        self._set_skills(instance, names)
        return instance


class JobListSerializer(JobSerializer):
    """Cards in a list: no long texts."""

    class Meta(JobSerializer.Meta):
        fields = [f for f in JobSerializer.Meta.fields if f not in ('description', 'requirements')]


def applicant_brief(user, request):
    p = getattr(user, 'profile', None)
    return {
        'id': user.id, 'name': user.name, 'phone': user.phone,
        'headline': p.headline if p else '', 'photo': image_url(request, p.photo) if p else None,
        'city': city_json(p.city) if p else None,
    }


class ApplicationSerializer(serializers.ModelSerializer):
    """The applicant's view: no internal company note."""

    status_label = serializers.CharField(source='get_status_display', read_only=True)
    job = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = ['id', 'job', 'cover_letter', 'status', 'status_label', 'interview_at', 'message',
                  'created_at', 'status_changed_at']
        read_only_fields = fields

    def get_job(self, obj):
        request = self.context.get('request')
        return {'id': obj.job_id, 'title': obj.job.title, 'company': company_brief(obj.job.company, request),
                'status': obj.job.status}


class CompanyApplicationSerializer(ApplicationSerializer):
    """The company's view: the applicant's contact details and the internal note."""

    applicant = serializers.SerializerMethodField()

    class Meta(ApplicationSerializer.Meta):
        fields = ApplicationSerializer.Meta.fields + ['applicant', 'company_note']
        read_only_fields = ['id', 'job', 'cover_letter', 'created_at', 'status_changed_at', 'applicant']

    def get_applicant(self, obj):
        return applicant_brief(obj.applicant, self.context.get('request'))

    def validate_status(self, value):
        if value not in Application.COMPANY_STATUSES:
            raise serializers.ValidationError('ما بتقدر تحط هالحالة.')
        if self.instance and self.instance.status == Application.Status.WITHDRAWN:
            raise serializers.ValidationError('المتقدّم سحب طلبو.')
        return value

    def validate(self, attrs):
        status = attrs.get('status', getattr(self.instance, 'status', None))
        if status == Application.Status.INTERVIEW and not attrs.get('interview_at', self.instance.interview_at):
            raise serializers.ValidationError({'interview_at': ['حدّد موعد المقابلة.']})
        return attrs
