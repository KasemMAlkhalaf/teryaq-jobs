from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.catalog.models import Category, City, Skill

MAX_IMAGE_BYTES = 3 * 1024 * 1024


def validate_image_size(f):
    if f.size > MAX_IMAGE_BYTES:
        raise ValidationError('حجم الصورة لازم يكون أقل من 3 ميغا.')


class Currency(models.TextChoices):
    SYP = 'SYP', 'ليرة سورية'
    USD = 'USD', 'دولار'


class Profile(models.Model):
    """Everything about a person as a worker. The three switches say which
    sections they appear in: open to a job, offering a trade nearby, or
    taking freelance projects. They can turn on any of them."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    photo = models.ImageField('الصورة', upload_to='profiles/', blank=True, validators=[validate_image_size])
    headline = models.CharField('المسمى', max_length=120, blank=True, help_text='مثلاً: محاسب بخبرة 5 سنين')
    bio = models.TextField('نبذة', max_length=2000, blank=True)
    city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='المدينة')
    skills = models.ManyToManyField(Skill, blank=True, verbose_name='المهارات')
    categories = models.ManyToManyField(
        Category, blank=True, verbose_name='المجالات', help_text='مجالات الوظائف والحرف والفريلانس اللي بيشتغل فيها'
    )
    show_phone = models.BooleanField('إظهار رقم الهاتف للناس', default=False)

    open_to_work = models.BooleanField('عم يدوّر على وظيفة', default=False)

    is_tradesperson = models.BooleanField('حرفي', default=False)
    lat = models.FloatField('خط العرض', null=True, blank=True)
    lng = models.FloatField('خط الطول', null=True, blank=True)
    service_radius_km = models.PositiveSmallIntegerField(
        'مسافة الخدمة (كم)', default=10, validators=[MinValueValidator(1), MaxValueValidator(200)]
    )

    is_freelancer = models.BooleanField('مستقل (فريلانس)', default=False)
    hourly_rate = models.PositiveIntegerField('السعر بالساعة', null=True, blank=True)
    rate_currency = models.CharField('العملة', max_length=3, choices=Currency.choices, default=Currency.USD)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'ملف شخصي'
        verbose_name_plural = 'الملفات الشخصية'

    def __str__(self):
        return self.user.name

    def completeness(self):
        """0–100: how much of the profile is filled in, to nudge people."""
        checks = [
            bool(self.photo), bool(self.headline), bool(self.bio), self.city_id is not None,
            self.skills.exists(), self.categories.exists(),
            self.experiences.exists(), self.educations.exists(),
        ]
        return round(100 * sum(checks) / len(checks))


class Experience(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='experiences')
    title = models.CharField('المسمى الوظيفي', max_length=120)
    company_name = models.CharField('الجهة', max_length=120)
    city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='المدينة')
    start_date = models.DateField('من')
    end_date = models.DateField('إلى', null=True, blank=True, help_text='فاضي إذا لسا عم يشتغل هون')
    description = models.TextField('الوصف', max_length=2000, blank=True)

    class Meta:
        ordering = ['-start_date']
        verbose_name = 'خبرة'
        verbose_name_plural = 'الخبرات'

    def __str__(self):
        return f'{self.title} — {self.company_name}'


class Education(models.Model):
    class Degree(models.TextChoices):
        SECONDARY = 'secondary', 'ثانوية'
        INSTITUTE = 'institute', 'معهد'
        BACHELOR = 'bachelor', 'إجازة جامعية'
        MASTER = 'master', 'ماجستير'
        PHD = 'phd', 'دكتوراه'
        COURSE = 'course', 'دورة / شهادة'

    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='educations')
    school = models.CharField('الجامعة أو المعهد', max_length=150)
    degree = models.CharField('الشهادة', max_length=12, choices=Degree.choices)
    field = models.CharField('الاختصاص', max_length=120, blank=True)
    start_year = models.PositiveSmallIntegerField(
        'سنة البداية', null=True, blank=True, validators=[MinValueValidator(1950), MaxValueValidator(2100)]
    )
    end_year = models.PositiveSmallIntegerField(
        'سنة التخرج', null=True, blank=True, validators=[MinValueValidator(1950), MaxValueValidator(2100)]
    )

    class Meta:
        ordering = ['-end_year', '-start_year']
        verbose_name = 'دراسة'
        verbose_name_plural = 'الدراسة'

    def __str__(self):
        return f'{self.get_degree_display()} — {self.school}'


class Company(models.Model):
    """An employer that posts jobs. Created by a user, who becomes its owner;
    the owner can add recruiters. Teryaq staff verify real companies."""

    class Size(models.TextChoices):
        S1 = '1-10', '1 – 10'
        S2 = '11-50', '11 – 50'
        S3 = '51-200', '51 – 200'
        S4 = '201+', 'أكتر من 200'

    name = models.CharField('اسم الشركة', max_length=150)
    logo = models.ImageField('الشعار', upload_to='companies/', blank=True, validators=[validate_image_size])
    about = models.TextField('عن الشركة', max_length=4000, blank=True)
    category = models.ForeignKey(
        Category, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='المجال',
        limit_choices_to={'kind': Category.JOB},
    )
    city = models.ForeignKey(City, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='المدينة')
    address = models.CharField('العنوان', max_length=200, blank=True)
    website = models.URLField('الموقع', blank=True)
    phone = models.CharField('هاتف الشركة', max_length=20, blank=True)
    size = models.CharField('عدد الموظفين', max_length=8, choices=Size.choices, blank=True)
    is_verified = models.BooleanField('موثّقة', default=False)
    is_active = models.BooleanField('فعّالة', default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name='+', verbose_name='أنشأها'
    )
    created_at = models.DateTimeField('تاريخ الإنشاء', auto_now_add=True)

    class Meta:
        ordering = ['-is_verified', 'name']
        verbose_name = 'شركة'
        verbose_name_plural = 'الشركات'

    def __str__(self):
        return self.name

    def member(self, user):
        if not user or not user.is_authenticated:
            return None
        return self.members.filter(user=user).first()


class CompanyMember(models.Model):
    class Role(models.TextChoices):
        OWNER = 'owner', 'مالك'
        RECRUITER = 'recruiter', 'مسؤول توظيف'

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='members')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='company_memberships')
    role = models.CharField('الدور', max_length=10, choices=Role.choices, default=Role.RECRUITER)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'عضو شركة'
        verbose_name_plural = 'أعضاء الشركات'
        constraints = [models.UniqueConstraint(fields=['company', 'user'], name='member_once_per_company')]

    def __str__(self):
        return f'{self.user.name} — {self.company.name} ({self.get_role_display()})'
