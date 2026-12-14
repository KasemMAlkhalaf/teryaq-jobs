from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.catalog.models import Category, Skill


class Project(models.Model):
    """A remote job for a freelancer. All money is in Syrian pounds, because
    the escrow runs through Teryaq Bank."""

    class Status(models.TextChoices):
        OPEN = 'open', 'عم يستقبل عروض'
        IN_PROGRESS = 'in_progress', 'قيد التنفيذ'
        COMPLETED = 'completed', 'مكتمل'
        CANCELLED = 'cancelled', 'ملغى'

    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='projects',
                               verbose_name='صاحب المشروع')
    title = models.CharField('العنوان', max_length=140)
    description = models.TextField('الوصف', max_length=6000)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name='المجال',
                                 limit_choices_to={'kind': Category.FREELANCE})
    skills = models.ManyToManyField(Skill, blank=True, verbose_name='المهارات')
    budget_min = models.PositiveIntegerField('الميزانية من (ل.س)')
    budget_max = models.PositiveIntegerField('الميزانية لـ (ل.س)')
    duration_days = models.PositiveSmallIntegerField('المدة (أيام)', validators=[MinValueValidator(1),
                                                                                 MaxValueValidator(365)])
    status = models.CharField('الحالة', max_length=12, choices=Status.choices, default=Status.OPEN)
    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name='freelance_work', verbose_name='المستقل')
    accepted_proposal = models.OneToOneField('Proposal', null=True, blank=True, on_delete=models.SET_NULL,
                                             related_name='+')
    created_at = models.DateTimeField('تاريخ النشر', auto_now_add=True)
    hired_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'مشروع'
        verbose_name_plural = 'المشاريع'

    def __str__(self):
        return self.title


class Proposal(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'بانتظار الرد'
        ACCEPTED = 'accepted', 'مقبول'
        REJECTED = 'rejected', 'مرفوض'
        WITHDRAWN = 'withdrawn', 'مسحوب'

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='proposals')
    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='proposals',
                                   verbose_name='المستقل')
    amount = models.PositiveIntegerField('المبلغ (ل.س)')
    days = models.PositiveSmallIntegerField('مدة التسليم (أيام)', validators=[MinValueValidator(1),
                                                                             MaxValueValidator(365)])
    cover_letter = models.TextField('العرض', max_length=3000)
    status = models.CharField('الحالة', max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = 'عرض'
        verbose_name_plural = 'العروض'
        constraints = [models.UniqueConstraint(fields=['project', 'freelancer'], name='one_proposal_per_freelancer')]


class Milestone(models.Model):
    """A piece of the project paid on its own.

    pending → (client pays into escrow) awaiting_payment → funded →
    (freelancer delivers) submitted → (client approves) released.
    A funded milestone not yet delivered can be refunded; a delivered one the
    client disputes waits for Teryaq staff to release or refund it."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'بانتظار الدفع'
        AWAITING_PAYMENT = 'awaiting_payment', 'عم ينتظر تأكيد البنك'
        FUNDED = 'funded', 'المبلغ محجوز'
        SUBMITTED = 'submitted', 'تم التسليم'
        DISPUTED = 'disputed', 'خلاف عند الإدارة'
        RELEASED = 'released', 'تم الدفع للمستقل'
        REFUNDED = 'refunded', 'رجع المبلغ'
        CANCELLED = 'cancelled', 'ملغى'

    CLOSED = [Status.RELEASED, Status.REFUNDED, Status.CANCELLED]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='milestones')
    title = models.CharField('المرحلة', max_length=140)
    amount = models.PositiveIntegerField('المبلغ (ل.س)', validators=[MinValueValidator(1000)])
    order = models.PositiveSmallIntegerField(default=0)
    due_date = models.DateField('موعد التسليم', null=True, blank=True)
    status = models.CharField('الحالة', max_length=17, choices=Status.choices, default=Status.PENDING)
    intent_id = models.CharField('رقم عملية البنك', max_length=64, blank=True, db_index=True)
    pay_link = models.CharField(max_length=200, blank=True)
    funded_at = models.DateTimeField(null=True, blank=True)
    delivery_note = models.TextField('ملاحظة التسليم', max_length=3000, blank=True)
    delivery_link = models.URLField('رابط التسليم', blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    revision_note = models.CharField('طلب تعديل', max_length=600, blank=True)
    dispute_reason = models.CharField('سبب الخلاف', max_length=600, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'مرحلة'
        verbose_name_plural = 'المراحل'

    def __str__(self):
        return f'{self.project.title} — {self.title}'


class Payout(models.Model):
    """Money Teryaq owes a freelancer for a released milestone. The bank has
    no merchant-to-person transfer yet, so staff send it from the bank and
    mark it paid here with the bank reference."""

    class Status(models.TextChoices):
        OWED = 'owed', 'مستحق'
        PAID = 'paid', 'مدفوع'

    milestone = models.OneToOneField(Milestone, on_delete=models.PROTECT, related_name='payout')
    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='payouts',
                                   verbose_name='المستقل')
    gross = models.PositiveIntegerField('المبلغ')
    fee = models.PositiveIntegerField('عمولة ترياق')
    net = models.PositiveIntegerField('الصافي للمستقل')
    status = models.CharField('الحالة', max_length=5, choices=Status.choices, default=Status.OWED)
    reference = models.CharField('مرجع التحويل بالبنك', max_length=80, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['status', 'created_at']
        verbose_name = 'مستحق مستقل'
        verbose_name_plural = 'مستحقات المستقلين'

    @staticmethod
    def split(amount):
        fee = amount * settings.JOBS_FREELANCE_FEE_PERCENT // 100
        return fee, amount - fee


class FreelanceReview(models.Model):
    project = models.OneToOneField(Project, on_delete=models.CASCADE, related_name='review')
    freelancer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='freelance_reviews')
    rating = models.PositiveSmallIntegerField('التقييم', validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.CharField('تعليق', max_length=600, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'تقييم مستقل'
        verbose_name_plural = 'تقييمات المستقلين'
