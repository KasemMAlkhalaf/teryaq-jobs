from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.catalog.models import Category, City, Skill
from apps.freelance.models import Milestone, Payout, Project
from apps.jobs.models import Application, Job
from apps.notifications.models import Notification
from apps.profiles.models import Company, CompanyMember, Profile
from apps.tests import PW, make_user


@override_settings(TERYAQ_BANK_FAKE=True)
class DashboardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = make_user('0944000001', 'مالك')
        self.recruiter = make_user('0944000002', 'موظف')
        self.seeker = make_user('0944000003', 'باحث')
        self.outsider = make_user('0944000004', 'غريب')
        self.staff = make_user('0944000005', 'فريق')
        self.staff.is_staff = True
        self.staff.save()
        for u in (self.owner, self.recruiter, self.seeker, self.outsider, self.staff):
            Profile.objects.get_or_create(user=u)
        self.company = Company.objects.create(name='شركة', created_by=self.owner)
        CompanyMember.objects.create(company=self.company, user=self.owner, role='owner')
        CompanyMember.objects.create(company=self.company, user=self.recruiter, role='recruiter')
        self.cat = Category.objects.filter(kind=Category.JOB).first()
        self.city = City.objects.first()

    def signin(self, user):
        r = self.client.post('/dash/login', {'phone': user.phone, 'password': PW})
        self.assertEqual(r.status_code, 302)

    def job_data(self, **kw):
        data = {'title': 'محاسب', 'category': self.cat.id, 'city': self.city.id, 'employment_type': 'full_time',
                'workplace': 'onsite', 'level': 'mid', 'currency': 'SYP', 'salary_min': 1000000,
                'salary_max': 2000000, 'description': 'وصف', 'skills_text': 'Excel، مهارة غريبة'}
        data.update(kw)
        return data

    def test_login_and_access(self):
        self.assertEqual(self.client.get('/dash/').status_code, 302)
        r = self.client.post('/dash/login', {'phone': '0944000001', 'password': 'wrong'})
        self.assertContains(r, 'غلط')
        self.signin(self.owner)
        # one company: straight to it
        self.assertRedirects(self.client.get('/dash/'), f'/dash/c/{self.company.id}')
        self.assertEqual(self.client.get(f'/dash/c/{self.company.id}').status_code, 200)
        self.assertEqual(self.client.get('/dash/staff').status_code, 404)
        self.client.post('/dash/logout')
        self.signin(self.outsider)
        self.assertEqual(self.client.get(f'/dash/c/{self.company.id}').status_code, 404)

    def test_login_throttle(self):
        for _ in range(10):
            self.client.post('/dash/login', {'phone': '0944000001', 'password': 'wrong'})
        r = self.client.post('/dash/login', {'phone': '0944000001', 'password': PW})
        self.assertContains(r, 'محاولات كتير')

    def test_post_job_publish_and_manage_applicant(self):
        self.signin(self.recruiter)
        r = self.client.post(f'/dash/c/{self.company.id}/jobs/new', self.job_data(publish='1'))
        job = Job.objects.get(title='محاسب')
        self.assertRedirects(r, f'/dash/c/{self.company.id}/jobs/{job.id}')
        self.assertEqual(job.status, Job.Status.OPEN)
        self.assertEqual(job.posted_by, self.recruiter)
        self.assertFalse(Skill.objects.get(name='مهارة غريبة').is_approved)
        app = Application.objects.create(job=job, applicant=self.seeker, cover_letter='بدي اشتغل')
        r = self.client.get(f'/dash/c/{self.company.id}/jobs/{job.id}')
        self.assertContains(r, 'باحث')
        r = self.client.get(f'/dash/c/{self.company.id}/applications/{app.id}')
        self.assertContains(r, 'بدي اشتغل')
        self.assertContains(r, self.seeker.phone)
        # interview needs a time
        r = self.client.post(f'/dash/c/{self.company.id}/applications/{app.id}', {'status': 'interview'})
        self.assertContains(r, 'حدّد موعد المقابلة')
        r = self.client.post(f'/dash/c/{self.company.id}/applications/{app.id}',
                             {'status': 'interview', 'interview_at': '2030-01-05T10:00', 'message': 'تعال'})
        app.refresh_from_db()
        self.assertEqual(app.status, 'interview')
        self.assertTrue(Notification.objects.filter(user=self.seeker, kind='application_status').exists())
        # another company's application is out of reach
        other = Company.objects.create(name='تانية')
        CompanyMember.objects.create(company=other, user=self.recruiter, role='owner')
        self.assertEqual(self.client.get(f'/dash/c/{other.id}/applications/{app.id}').status_code, 404)
        # close; a published job can't be deleted
        self.client.post(f'/dash/c/{self.company.id}/jobs/{job.id}/close')
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.CLOSED)
        self.client.post(f'/dash/c/{self.company.id}/jobs/{job.id}/delete')
        self.assertTrue(Job.objects.filter(pk=job.id).exists())

    def test_draft_validation_and_delete(self):
        self.signin(self.owner)
        r = self.client.post(f'/dash/c/{self.company.id}/jobs/new', self.job_data(salary_min=5, salary_max=1))
        self.assertContains(r, 'الحد الأعلى')
        self.client.post(f'/dash/c/{self.company.id}/jobs/new', self.job_data())
        job = Job.objects.get()
        self.assertEqual(job.status, Job.Status.DRAFT)
        self.client.post(f'/dash/c/{self.company.id}/jobs/{job.id}/delete')
        self.assertFalse(Job.objects.exists())

    def test_team(self):
        self.signin(self.recruiter)
        r = self.client.post(f'/dash/c/{self.company.id}/team', {'phone': self.seeker.phone, 'role': 'recruiter'})
        self.assertEqual(r.status_code, 404)  # only owners add
        self.client.post('/dash/logout')
        self.signin(self.owner)
        r = self.client.post(f'/dash/c/{self.company.id}/team', {'phone': '0944999999', 'role': 'recruiter'})
        self.assertContains(r, 'ما في حساب')
        self.client.post(f'/dash/c/{self.company.id}/team', {'phone': self.seeker.phone, 'role': 'recruiter'})
        self.assertTrue(self.company.members.filter(user=self.seeker).exists())
        me = self.company.members.get(user=self.owner)
        self.client.post(f'/dash/c/{self.company.id}/team/{me.id}/remove')
        self.assertTrue(self.company.members.filter(user=self.owner).exists())  # last owner stays

    def test_company_create_and_edit(self):
        self.signin(self.outsider)
        self.client.post('/dash/companies/new', {'name': 'جديدة', 'phone': '011 222 3344'})
        c = Company.objects.get(name='جديدة')
        self.assertEqual(c.phone, '0112223344')
        self.assertFalse(c.is_verified)
        self.client.post(f'/dash/c/{c.id}/edit', {'name': 'جديدة 2'})
        c.refresh_from_db()
        self.assertEqual(c.name, 'جديدة 2')

    def test_staff_verify_skills_dispute_payout(self):
        self.signin(self.staff)
        self.assertEqual(self.client.get('/dash/staff').status_code, 200)
        self.client.post('/dash/staff/companies', {'id': self.company.id, 'what': 'verify'})
        self.company.refresh_from_db()
        self.assertTrue(self.company.is_verified)
        self.assertTrue(Notification.objects.filter(user=self.owner, kind='company_verified').exists())
        s = Skill.objects.create(name='جديدة', is_approved=False)
        self.client.post('/dash/staff/skills', {'ids': [s.id], 'what': 'approve'})
        s.refresh_from_db()
        self.assertTrue(s.is_approved)

        fl_cat = Category.objects.filter(kind=Category.FREELANCE).first()
        p = Project.objects.create(client=self.owner, freelancer=self.seeker, title='مشروع', description='.',
                                   category=fl_cat, budget_min=1000, budget_max=5000, duration_days=3,
                                   status=Project.Status.IN_PROGRESS)
        m = Milestone.objects.create(project=p, title='مرحلة', amount=100000, status=Milestone.Status.DISPUTED,
                                     dispute_reason='ما عجبني')
        r = self.client.get('/dash/staff/disputes')
        self.assertContains(r, 'ما عجبني')
        self.client.post('/dash/staff/disputes', {'id': m.id, 'what': 'release'})
        m.refresh_from_db()
        self.assertEqual(m.status, Milestone.Status.RELEASED)
        payout = Payout.objects.get(milestone=m)
        self.assertEqual((payout.fee, payout.net), (10000, 90000))
        self.client.post('/dash/staff/payouts', {'id': payout.id})
        payout.refresh_from_db()
        self.assertEqual(payout.status, Payout.Status.OWED)  # a reference is required
        self.client.post('/dash/staff/payouts', {'id': payout.id, 'reference': 'TX-1'})
        payout.refresh_from_db()
        self.assertEqual((payout.status, payout.reference, payout.paid_by), ('paid', 'TX-1', self.staff))
        self.assertTrue(Notification.objects.filter(user=self.seeker, kind='payout_paid').exists())
        self.assertEqual(self.client.get('/dash/staff/payouts?show=paid').status_code, 200)
