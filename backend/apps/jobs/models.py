from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Category, City, Skill
from apps.profiles.models import Company, Currency


class Job(models.Model):
    class Type(models.TextChoices):
        FULL_TIME = 'full_time', 'دوام كامل'
        PART_TIME = 'part_time', 'دوام جزئي'
        CONTRACT = 'contract', 'عقد مؤقت'
        INTERNSHIP = 'internship', 'تدريب'

    class Workplace(models.TextChoices):
        ONSITE = 'onsite', 'بالمكتب'
        REMOTE = 'remote', 'عن بعد'
        HYBRID = 'hybrid', 'مختلط'

    class Level(models.TextChoices):
        NONE = 'none', 'بلا خبرة'
        JUNIOR = 'junior', 'مبتدئ (1–2 سنة)'
        MID = 'mid', 'متوسط (3–5 سنين)'
        SENIOR = 'senior', 'خبير (+5 سنين)'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'مسودة'
        OPEN = 'open', 'منشورة'
        CLOSED = 'closed', 'مسكّرة'

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='jobs', verbose_name='الشركة')
    posted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+')
    title = models.CharField('المسمى', max_length=120)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name='المجال',
                                 limit_choices_to={'kind': Category.JOB})
    city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='المدينة')
    description = models.TextField('الوصف', max_length=6000)
    requirements = models.TextField('المتطلبات', max_length=4000, blank=True)
    employment_type = models.CharField('نوع الدوام', max_length=12, choices=Type.choices, default=Type.FULL_TIME)
    workplace = models.CharField('مكان العمل', max_length=8, choices=Workplace.choices, default=Workplace.ONSITE)
    level = models.CharField('الخبرة المطلوبة', max_length=8, choices=Level.choices, default=Level.JUNIOR)
    salary_min = models.PositiveIntegerField('الراتب من', null=True, blank=True)
    salary_max = models.PositiveIntegerField('الراتب لـ', null=True, blank=True)
    currency = models.CharField('العملة', max_length=3, choices=Currency.choices, default=Currency.SYP)
    skills = models.ManyToManyField(Skill, blank=True, verbose_name='المهارات')
    deadline = models.DateField('آخر موعد للتقديم', null=True, blank=True)
    status = models.CharField('الحالة', max_length=8, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField('تاريخ النشر', null=True, blank=True)
    views = models.PositiveIntegerField('المشاهدات', default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-published_at', '-created_at']
        verbose_name = 'وظيفة'
        verbose_name_plural = 'الوظائف'
        indexes = [models.Index(fields=['status', '-published_at'])]

    def __str__(self):
        return f'{self.title} — {self.company.name}'

    def clean(self):
        if self.salary_min and self.salary_max and self.salary_max < self.salary_min:
            raise ValidationError({'salary_max': 'الحد الأعلى أقل من الأدنى.'})

    @property
    def is_accepting(self):
        return (self.status == self.Status.OPEN and self.company.is_active
                and (self.deadline is None or self.deadline >= timezone.localdate()))

    @classmethod
    def visible(cls):
        """Jobs anyone can see and apply to."""
        return cls.objects.filter(status=cls.Status.OPEN, company__is_active=True).filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())
        )


class Application(models.Model):
    class Status(models.TextChoices):
        NEW = 'new', 'جديد'
        REVIEWING = 'reviewing', 'قيد المراجعة'
        INTERVIEW = 'interview', 'مقابلة'
        OFFERED = 'offered', 'عرض عمل'
        HIRED = 'hired', 'تم التوظيف'
        REJECTED = 'rejected', 'مرفوض'
        WITHDRAWN = 'withdrawn', 'منسحب'

    # what the company may move an application to
    COMPANY_STATUSES = [Status.REVIEWING, Status.INTERVIEW, Status.OFFERED, Status.HIRED, Status.REJECTED]
    FINAL = [Status.HIRED, Status.REJECTED, Status.WITHDRAWN]

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='applications', verbose_name='الوظيفة')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='applications',
                                  verbose_name='المتقدّم')
    cover_letter = models.TextField('رسالة التقديم', max_length=3000, blank=True)
    status = models.CharField('الحالة', max_length=10, choices=Status.choices, default=Status.NEW)
    interview_at = models.DateTimeField('موعد المقابلة', null=True, blank=True)
    message = models.CharField('رسالة للمتقدّم', max_length=500, blank=True,
                               help_text='بيشوفها المتقدّم مع الحالة')
    company_note = models.TextField('ملاحظة داخلية', max_length=2000, blank=True,
                                    help_text='بيشوفها فريق الشركة بس')
    created_at = models.DateTimeField('تاريخ التقديم', auto_now_add=True)
    status_changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'طلب توظيف'
        verbose_name_plural = 'طلبات التوظيف'
        constraints = [models.UniqueConstraint(fields=['job', 'applicant'], name='apply_once_per_job')]

    def __str__(self):
        return f'{self.applicant.name} ← {self.job.title}'


class SavedJob(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_jobs')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['user', 'job'], name='save_job_once')]
