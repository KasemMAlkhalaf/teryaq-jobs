"""Made-up demo data: people, tradespeople, freelancers and companies.
Nothing here is real. All demo accounts use phones +96399900xxxx and the
password Demo12345; `--clear` removes them again."""
from datetime import date

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalog.models import Category, City, Skill, load_catalog
from apps.profiles.models import Company, CompanyMember, Education, Experience, Profile

User = get_user_model()
PASSWORD = 'Demo12345'
PREFIX = '+96399900'

# phone suffix, name, city, headline, flags, categories, skills, (lat, lng)
PEOPLE = [
    ('0001', 'مدير ترياق جوب', 'دمشق', 'حساب الإدارة التجريبي', {}, [], [], None),
    ('0002', 'سامر الحلبي', 'دمشق', 'محاسب بخبرة 6 سنين', {'open_to_work': True},
     ['accounting'], ['محاسبة', 'Microsoft Excel', 'برنامج الأمين'], None),
    ('0003', 'ريم الخطيب', 'حلب', 'مطوّرة تطبيقات Flutter', {'open_to_work': True, 'is_freelancer': True,
                                                         'hourly_rate': 12},
     ['it', 'mobile-dev'], ['Flutter', 'Python', 'SQL'], None),
    ('0004', 'أبو خالد السبّاك', 'دمشق', 'سبّاك وتمديدات صحية', {'is_tradesperson': True},
     ['plumbing'], ['سباكة'], (33.5102, 36.2913)),
    ('0005', 'وسيم الكهربجي', 'جرمانا', 'كهربائي منازل وطاقة شمسية', {'is_tradesperson': True},
     ['electrical', 'solar'], ['تمديدات كهربائية', 'تركيب طاقة شمسية'], (33.4876, 36.3524)),
    ('0006', 'لمى درويش', 'اللاذقية', 'مصممة جرافيك وهويات بصرية', {'is_freelancer': True, 'hourly_rate': 10},
     ['graphic-design'], ['Photoshop', 'Illustrator'], None),
    ('0007', 'باسل منصور', 'حمص', 'مدير موارد بشرية بشركة تجريبية', {}, [], [], None),
    ('0008', 'هبة العلي', 'دمشق', 'مسؤولة توظيف', {}, [], [], None),
]

COMPANIES = [
    ('شركة الياسمين للتجارة (تجريبية)', '0007', 'sales', 'حمص', '11-50', True,
     'شركة تجريبية لتوزيع المواد الغذائية بالمنطقة الوسطى.'),
    ('مخابر الشام الطبية (تجريبية)', '0007', 'medical', 'دمشق', '51-200', False,
     'مخبر تحاليل تجريبي بأكتر من فرع.'),
    ('برمجيات قاسيون (تجريبية)', '0008', 'it', 'دمشق', '1-10', True,
     'استوديو برمجيات تجريبي بيعمل تطبيقات ومواقع.'),
]


class Command(BaseCommand):
    help = 'تحميل بيانات تجريبية (مو حقيقية). --clear لحذفها.'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='احذف البيانات التجريبية')

    @transaction.atomic
    def handle(self, *args, clear=False, **options):
        if clear:
            Company.objects.filter(members__user__phone__startswith=PREFIX).distinct().delete()
            n, _ = User.objects.filter(phone__startswith=PREFIX).delete()
            self.stdout.write(self.style.SUCCESS(f'انحذفت البيانات التجريبية ({n} سجل).'))
            return

        load_catalog()
        cats = {c.slug: c for c in Category.objects.all()}
        users = {}
        for suffix, name, city, headline, flags, cat_slugs, skills, loc in PEOPLE:
            user = User.objects.filter(phone=PREFIX + suffix).first()
            if user is None:
                user = User.objects.create_user(PREFIX + suffix, PASSWORD, name=name)
            if suffix == '0001':
                # The public demo prints this password, so there it only gets the
                # staff dashboard, not the full Django admin.
                user.is_staff, user.is_superuser = True, not settings.JOBS_DEMO
                user.save(update_fields=['is_staff', 'is_superuser'])
            users[suffix] = user
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.headline = headline
            profile.city = City.objects.filter(name=city).first()
            profile.bio = f'{headline}. هاد ملف تجريبي مو لشخص حقيقي.'
            for k, v in flags.items():
                setattr(profile, k, v)
            if loc:
                profile.lat, profile.lng = loc
                profile.show_phone = True
            profile.save()
            profile.categories.set([cats[s] for s in cat_slugs])
            profile.skills.set([Skill.from_name(s) for s in skills])

        sameer = users['0002'].profile
        if not sameer.experiences.exists():
            Experience.objects.create(profile=sameer, title='محاسب', company_name='شركة تجريبية للتجارة',
                                      city=sameer.city, start_date=date(2019, 3, 1), end_date=date(2024, 6, 30),
                                      description='قيود يومية، تسويات بنكية، تقارير شهرية.')
            Education.objects.create(profile=sameer, school='جامعة دمشق', degree=Education.Degree.BACHELOR,
                                     field='محاسبة', start_year=2014, end_year=2018)
        reem = users['0003'].profile
        if not reem.educations.exists():
            Education.objects.create(profile=reem, school='جامعة حلب', degree=Education.Degree.BACHELOR,
                                     field='هندسة معلوماتية', start_year=2016, end_year=2021)

        for name, owner, cat, city, size, verified, about in COMPANIES:
            company = Company.objects.filter(name=name).first() or Company(name=name)
            company.category = cats[cat]
            company.city = City.objects.filter(name=city).first()
            company.size, company.is_verified, company.about = size, verified, about
            company.created_by = users[owner]
            company.save()
            CompanyMember.objects.get_or_create(company=company, user=users[owner],
                                                defaults={'role': CompanyMember.Role.OWNER})
        lab = Company.objects.get(name=COMPANIES[1][0])
        CompanyMember.objects.get_or_create(company=lab, user=users['0008'],
                                            defaults={'role': CompanyMember.Role.RECRUITER})

        self._jobs(cats, users)
        self._trades(cats, users)
        self._freelance(cats, users)

        self.stdout.write(self.style.SUCCESS(
            f'جاهز: {len(PEOPLE)} حسابات و{len(COMPANIES)} شركات تجريبية. '
            f'كلمة السر لكل الحسابات {PASSWORD}، والإدارة 0999000001.'
        ))

    def _jobs(self, cats, users):
        from django.utils import timezone

        from apps.jobs.models import Application, Job

        rows = [
            (0, 'مندوب مبيعات (تجريبي)', 'sales', 'حمص', 'full_time', 'onsite', 'junior', 1500000, 2500000, 'SYP',
             ['مبيعات ميدانية', 'قيادة سيارة']),
            (0, 'محاسب (تجريبي)', 'accounting', 'حمص', 'full_time', 'onsite', 'mid', 2500000, 4000000, 'SYP',
             ['محاسبة', 'برنامج الأمين', 'Microsoft Excel']),
            (1, 'فني مخبر (تجريبي)', 'medical', 'دمشق', 'full_time', 'onsite', 'junior', None, None, 'SYP', []),
            (1, 'موظف استقبال (تجريبي)', 'customer-service', 'دمشق', 'part_time', 'onsite', 'none', 1000000, 1500000,
             'SYP', ['خدمة عملاء']),
            (2, 'مطوّر Flutter (تجريبي)', 'it', 'دمشق', 'full_time', 'hybrid', 'mid', 400, 700, 'USD',
             ['Flutter', 'SQL']),
            (2, 'متدرب برمجة (تجريبي)', 'it', 'دمشق', 'internship', 'remote', 'none', None, None, 'USD',
             ['Python', 'Django']),
        ]
        companies = [Company.objects.get(name=c[0]) for c in COMPANIES]
        for ci, title, cat, city, typ, wp, lvl, lo, hi, cur, skills in rows:
            job, created = Job.objects.get_or_create(
                company=companies[ci], title=title,
                defaults=dict(category=cats[cat], city=City.objects.filter(name=city).first(), employment_type=typ,
                              workplace=wp, level=lvl, salary_min=lo, salary_max=hi, currency=cur,
                              description=f'{title}: إعلان تجريبي لعرض المنصة، مو وظيفة حقيقية.',
                              requirements='التزام، روح فريق، ورغبة بالتعلّم.', status=Job.Status.OPEN,
                              published_at=timezone.now(), posted_by=companies[ci].created_by))
            if created:
                job.skills.set([Skill.from_name(s) for s in skills])
        flutter_job = Job.objects.get(title='مطوّر Flutter (تجريبي)')
        Application.objects.get_or_create(job=flutter_job, applicant=users['0003'],
                                          defaults={'cover_letter': 'عندي خبرة سنتين بـ Flutter.'})
        accountant = Job.objects.get(title='محاسب (تجريبي)')
        Application.objects.get_or_create(job=accountant, applicant=users['0002'],
                                          defaults={'cover_letter': 'مهتم بالوظيفة.', 'status': 'reviewing'})

    def _trades(self, cats, users):
        from apps.trades.models import Quote, ServiceRequest

        sr, created = ServiceRequest.objects.get_or_create(
            customer=users['0002'], title='تسريب مي تحت المجلى (تجريبي)',
            defaults=dict(category=cats['plumbing'], city=City.objects.filter(name='دمشق').first(),
                          lat=33.5150, lng=36.2850, address='عنوان تجريبي', budget=150000,
                          description='في تسريب خفيف من البارحة.'))
        if created:
            Quote.objects.create(request=sr, pro=users['0004'], price=120000, eta='اليوم العصر',
                                 message='بجيب القطع معي.')
        ServiceRequest.objects.get_or_create(
            customer=users['0006'], title='تركيب ألواح طاقة شمسية (تجريبي)',
            defaults=dict(category=cats['solar'], city=City.objects.filter(name='جرمانا').first(),
                          lat=33.4900, lng=36.3450, address='عنوان تجريبي', description='4 ألواح وإنفرتر.'))

    def _freelance(self, cats, users):
        from apps.freelance.models import Project, Proposal

        p, created = Project.objects.get_or_create(
            client=users['0007'], title='تصميم هوية لشركة توزيع (تجريبي)',
            defaults=dict(category=cats['graphic-design'], budget_min=500000, budget_max=1200000, duration_days=10,
                          description='شعار، ألوان، وكرت شخصي. مشروع تجريبي.'))
        if created:
            p.skills.set([Skill.from_name('Illustrator')])
            Proposal.objects.create(project=p, freelancer=users['0006'], amount=900000, days=8,
                                    cover_letter='اشتغلت هويات لشركات مشابهة، رح ابعتلك نماذج.')
        q, created = Project.objects.get_or_create(
            client=users['0008'], title='تطبيق حجز مواعيد لمخبر (تجريبي)',
            defaults=dict(category=cats['mobile-dev'], budget_min=3000000, budget_max=6000000, duration_days=45,
                          description='تطبيق Android بسيط لحجز مواعيد التحاليل. مشروع تجريبي.'))
        if created:
            q.skills.set([Skill.from_name('Flutter')])
