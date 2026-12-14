from django.db import models


class Governorate(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField('الاسم', max_length=60)
    lat = models.FloatField()
    lng = models.FloatField()
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order']
        verbose_name = 'محافظة'
        verbose_name_plural = 'المحافظات'

    def __str__(self):
        return self.name


class City(models.Model):
    governorate = models.ForeignKey(Governorate, on_delete=models.CASCADE, related_name='cities')
    name = models.CharField('الاسم', max_length=60)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['governorate__order', 'order']
        verbose_name = 'مدينة'
        verbose_name_plural = 'المدن'
        constraints = [models.UniqueConstraint(fields=['governorate', 'name'], name='city_unique_per_governorate')]

    def __str__(self):
        return f'{self.name} — {self.governorate.name}'


class Category(models.Model):
    """A field of work. `kind` says which section it belongs to: salaried
    jobs, trades (day work) or freelance."""

    JOB, TRADE, FREELANCE = 'job', 'trade', 'freelance'
    KINDS = [(JOB, 'وظائف'), (TRADE, 'حرف وشغل يومي'), (FREELANCE, 'فريلانس')]

    slug = models.SlugField(unique=True)
    kind = models.CharField('القسم', max_length=10, choices=KINDS)
    name = models.CharField('الاسم', max_length=80)
    icon = models.CharField('الأيقونة', max_length=40, blank=True, help_text='اسم أيقونة Material')
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField('ظاهر', default=True)

    class Meta:
        ordering = ['kind', 'order']
        verbose_name = 'تصنيف'
        verbose_name_plural = 'التصنيفات'

    def __str__(self):
        return f'{self.name} ({self.get_kind_display()})'


class Skill(models.Model):
    name = models.CharField('المهارة', max_length=60, unique=True)
    is_approved = models.BooleanField(
        'معتمدة', default=True, help_text='المهارات اللي بيضيفها المستخدمون بتنتظر الموافقة لتظهر بالاقتراحات.'
    )

    class Meta:
        ordering = ['name']
        verbose_name = 'مهارة'
        verbose_name_plural = 'المهارات'

    def __str__(self):
        return self.name

    @classmethod
    def from_name(cls, name: str):
        """The skill with this name (case and spacing ignored), created
        unapproved if nobody used it before."""
        clean = ' '.join(str(name).split())[:60]
        if not clean:
            return None
        found = cls.objects.filter(name__iexact=clean).first()
        return found or cls.objects.create(name=clean, is_approved=False)


def load_catalog(Governorate=Governorate, City=City, Category=Category, Skill=Skill):
    """Insert or update the reference data. Takes the model classes so the
    data migration can pass its historical models."""
    from .data import CATEGORIES, GOVERNORATES, SKILLS

    for gi, (slug, name, (lat, lng), cities) in enumerate(GOVERNORATES):
        gov, _ = Governorate.objects.update_or_create(
            slug=slug, defaults={'name': name, 'lat': lat, 'lng': lng, 'order': gi}
        )
        for ci, city in enumerate(cities):
            City.objects.update_or_create(governorate=gov, name=city, defaults={'order': ci})
    for kind, items in CATEGORIES.items():
        for i, (slug, name, icon) in enumerate(items):
            Category.objects.update_or_create(slug=slug, defaults={'kind': kind, 'name': name, 'icon': icon, 'order': i})
    for name in SKILLS:
        Skill.objects.get_or_create(name=name, defaults={'is_approved': True})
