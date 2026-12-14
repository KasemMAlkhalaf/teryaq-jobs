import math

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count

from apps.catalog.models import Category, City
from apps.profiles.models import Currency

SYRIA_BOUNDS = (32.0, 37.5, 35.5, 42.5)  # lat min, lat max, lng min, lng max


def in_syria(lat, lng):
    return SYRIA_BOUNDS[0] <= lat <= SYRIA_BOUNDS[1] and SYRIA_BOUNDS[2] <= lng <= SYRIA_BOUNDS[3]


def distance_km(lat1, lng1, lat2, lng2):
    """Great-circle distance (haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def box(lat, lng, km, prefix=''):
    """A lat/lng rectangle around a point, to narrow the query before the exact distance."""
    dlat = km / 111.0
    dlng = km / (111.0 * max(math.cos(math.radians(lat)), 0.2))
    return {f'{prefix}lat__gte': lat - dlat, f'{prefix}lat__lte': lat + dlat,
            f'{prefix}lng__gte': lng - dlng, f'{prefix}lng__lte': lng + dlng}


class ServiceRequest(models.Model):
    """Someone needs a tradesperson: nearby pros send quotes, the customer
    accepts one, the pro does the work, the customer confirms and rates.
    Payment is cash between them for now."""

    class When(models.TextChoices):
        ASAP = 'asap', 'بأسرع وقت'
        SCHEDULED = 'scheduled', 'بموعد محدد'

    class Status(models.TextChoices):
        OPEN = 'open', 'عم يستقبل عروض'
        ASSIGNED = 'assigned', 'تم اختيار حرفي'
        IN_PROGRESS = 'in_progress', 'الشغل ماشي'
        DONE = 'done', 'خلص'
        CANCELLED = 'cancelled', 'ملغى'

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='service_requests',
                                 verbose_name='الزبون')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name='الحرفة',
                                 limit_choices_to={'kind': Category.TRADE})
    title = models.CharField('شو المطلوب', max_length=120)
    description = models.TextField('التفاصيل', max_length=3000, blank=True)
    city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='المدينة')
    lat = models.FloatField('خط العرض')
    lng = models.FloatField('خط الطول')
    address = models.CharField('العنوان بالتفصيل', max_length=250, blank=True,
                               help_text='بيشوفو الحرفي اللي بينختار بس')
    when = models.CharField('الوقت', max_length=10, choices=When.choices, default=When.ASAP)
    preferred_date = models.DateTimeField('الموعد المفضّل', null=True, blank=True)
    budget = models.PositiveIntegerField('الميزانية التقريبية', null=True, blank=True)
    currency = models.CharField('العملة', max_length=3, choices=Currency.choices, default=Currency.SYP)
    status = models.CharField('الحالة', max_length=12, choices=Status.choices, default=Status.OPEN)
    pro = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                            related_name='trade_jobs', verbose_name='الحرفي')
    accepted_quote = models.OneToOneField('Quote', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    cancel_reason = models.CharField('سبب الإلغاء', max_length=250, blank=True)
    created_at = models.DateTimeField('تاريخ الطلب', auto_now_add=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    done_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'طلب خدمة'
        verbose_name_plural = 'طلبات الخدمة'
        indexes = [models.Index(fields=['status', 'category'])]

    def __str__(self):
        return self.title


class Quote(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'بانتظار الزبون'
        ACCEPTED = 'accepted', 'مقبول'
        REJECTED = 'rejected', 'مرفوض'
        WITHDRAWN = 'withdrawn', 'مسحوب'

    request = models.ForeignKey(ServiceRequest, on_delete=models.CASCADE, related_name='quotes')
    pro = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='quotes',
                            verbose_name='الحرفي')
    price = models.PositiveIntegerField('السعر')
    currency = models.CharField('العملة', max_length=3, choices=Currency.choices, default=Currency.SYP)
    message = models.CharField('رسالة', max_length=600, blank=True)
    eta = models.CharField('إيمتى بيقدر يجي', max_length=80, blank=True, help_text='مثلاً: اليوم العصر')
    status = models.CharField('الحالة', max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['price', 'created_at']
        verbose_name = 'عرض سعر'
        verbose_name_plural = 'عروض الأسعار'
        constraints = [models.UniqueConstraint(fields=['request', 'pro'], name='one_quote_per_pro')]


class Review(models.Model):
    request = models.OneToOneField(ServiceRequest, on_delete=models.CASCADE, related_name='review')
    pro = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='trade_reviews')
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    rating = models.PositiveSmallIntegerField('التقييم', validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.CharField('تعليق', max_length=600, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'تقييم'
        verbose_name_plural = 'التقييمات'


def pro_stats(user_ids):
    """{user_id: {'rating': 4.6, 'reviews': 12, 'done': 15}} for tradespeople."""
    stats = {uid: {'rating': None, 'reviews': 0, 'done': 0} for uid in user_ids}
    for row in Review.objects.filter(pro_id__in=user_ids).values('pro_id').annotate(a=Avg('rating'), n=Count('id')):
        stats[row['pro_id']].update(rating=round(row['a'], 1), reviews=row['n'])
    for row in ServiceRequest.objects.filter(pro_id__in=user_ids, status=ServiceRequest.Status.DONE).values(
            'pro_id').annotate(n=Count('id')):
        stats[row['pro_id']]['done'] = row['n']
    return stats
