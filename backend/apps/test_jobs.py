from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Category, City
from apps.jobs.models import Application, Job
from apps.notifications.models import Notification
from apps.profiles.models import Company, CompanyMember, Profile
from apps.tests import client_for, make_user


class JobsFlowTests(TestCase):
    def setUp(self):
        self.it = Category.objects.get(slug='it')
        self.damascus = City.objects.get(name='دمشق')
        self.aleppo = City.objects.get(name='حلب')
        self.owner = make_user('0944000001', 'مالك')
        self.company = Company.objects.create(name='شركة تجربة', created_by=self.owner)
        CompanyMember.objects.create(company=self.company, user=self.owner, role='owner')
        self.oc = client_for(self.owner)

        self.seeker = make_user('0944000002', 'باحث')
        p = Profile.objects.create(user=self.seeker, headline='مبرمج', open_to_work=True, city=self.damascus)
        p.categories.add(self.it)
        self.sc = client_for(self.seeker)

    def post_job(self, **extra):
        data = {'company_id': self.company.id, 'title': 'مطوّر Django', 'category_id': self.it.id,
                'city_id': self.damascus.id, 'description': 'شغل على منصة', 'salary_min': 300, 'salary_max': 600,
                'currency': 'USD', 'skills': ['Django', 'Python'], **extra}
        r = self.oc.post('/api/jobs', data, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def test_draft_is_hidden_until_published_and_matching_seekers_are_alerted(self):
        job = self.post_job()
        self.assertEqual(job['status'], 'draft')
        anon = APIClient()
        self.assertEqual(anon.get('/api/jobs').data['count'], 0)
        self.assertEqual(anon.get(f"/api/jobs/{job['id']}").status_code, 404)
        self.assertEqual(self.oc.get(f"/api/jobs/{job['id']}").status_code, 200)  # members see drafts

        r = self.oc.post(f"/api/jobs/{job['id']}/publish")
        self.assertEqual(r.data['status'], 'open')
        self.assertEqual(anon.get('/api/jobs').data['count'], 1)
        alerts = Notification.objects.filter(user=self.seeker, kind='job_alert')
        self.assertEqual(alerts.count(), 1)
        self.oc.post(f"/api/jobs/{job['id']}/close")
        self.oc.post(f"/api/jobs/{job['id']}/publish")
        self.assertEqual(alerts.count(), 1)  # re-opening doesn't alert again

    def test_no_alert_for_other_governorate_unless_remote(self):
        self.post_job(city_id=self.aleppo.id, publish=True)
        self.assertFalse(Notification.objects.filter(user=self.seeker, kind='job_alert').exists())
        self.post_job(city_id=self.aleppo.id, workplace='remote', publish=True)
        self.assertTrue(Notification.objects.filter(user=self.seeker, kind='job_alert').exists())

    def test_only_members_post_and_edit(self):
        r = self.sc.post('/api/jobs', {'company_id': self.company.id, 'title': 'x', 'category_id': self.it.id,
                                       'description': 'y'}, format='json')
        self.assertIn('company_id', r.data)
        job = self.post_job()
        self.assertEqual(self.sc.patch(f"/api/jobs/{job['id']}", {'title': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.sc.post(f"/api/jobs/{job['id']}/publish").status_code, 403)
        r = self.oc.patch(f"/api/jobs/{job['id']}", {'salary_max': 100}, format='json')
        self.assertIn('salary_max', r.data)

    def test_search_filters(self):
        self.post_job(publish=True)
        self.post_job(title='محاسب', category_id=Category.objects.get(slug='accounting').id, salary_min=100,
                      salary_max=200, skills=[], publish=True)
        anon = APIClient()
        self.assertEqual(anon.get('/api/jobs?q=django').data['count'], 1)
        self.assertEqual(anon.get(f'/api/jobs?category={self.it.id}').data['count'], 1)
        self.assertEqual(anon.get('/api/jobs?salary_min=500').data['count'], 1)
        self.assertEqual(anon.get(f'/api/jobs?governorate={self.damascus.governorate_id}').data['count'], 2)

    def test_expired_deadline_hides_job(self):
        job = self.post_job(publish=True)
        Job.objects.filter(pk=job['id']).update(deadline=timezone.localdate() - timedelta(days=1))
        self.assertEqual(APIClient().get('/api/jobs').data['count'], 0)
        r = self.sc.post(f"/api/jobs/{job['id']}/apply", {}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_apply_review_interview_hire(self):
        job = self.post_job(publish=True)
        r = self.sc.post(f"/api/jobs/{job['id']}/apply", {'cover_letter': 'مهتم'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        app_id = r.data['id']
        self.assertEqual(self.sc.post(f"/api/jobs/{job['id']}/apply", {}, format='json').status_code, 400)
        self.assertTrue(Notification.objects.filter(user=self.owner, kind='new_application').exists())
        self.assertEqual(self.oc.post(f"/api/jobs/{job['id']}/apply", {}, format='json').status_code, 400)

        listing = self.oc.get(f"/api/jobs/{job['id']}/applications").data
        self.assertEqual(listing['results'][0]['applicant']['name'], 'باحث')
        self.assertEqual(self.sc.get(f"/api/jobs/{job['id']}/applications").status_code, 403)

        r = self.oc.patch(f'/api/applications/{app_id}', {'status': 'interview'}, format='json')
        self.assertIn('interview_at', r.data)
        when = (timezone.now() + timedelta(days=2)).isoformat()
        r = self.oc.patch(f'/api/applications/{app_id}', {'status': 'interview', 'interview_at': when,
                                                          'company_note': 'كويس'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        mine = self.sc.get(f'/api/applications/{app_id}').data
        self.assertEqual(mine['status'], 'interview')
        self.assertNotIn('company_note', mine)  # internal
        self.assertTrue(Notification.objects.filter(user=self.seeker, kind='application_status').exists())
        self.assertEqual(self.sc.patch(f'/api/applications/{app_id}', {'status': 'hired'}, format='json').status_code, 403)
        self.assertEqual(self.oc.patch(f'/api/applications/{app_id}', {'status': 'new'}, format='json').status_code, 400)

        self.assertEqual(self.oc.patch(f'/api/applications/{app_id}', {'status': 'hired'}, format='json').status_code, 200)
        self.assertEqual(self.sc.post(f'/api/applications/{app_id}/withdraw').status_code, 400)  # final

    def test_withdraw_and_reapply(self):
        job = self.post_job(publish=True)
        app_id = self.sc.post(f"/api/jobs/{job['id']}/apply", {}, format='json').data['id']
        self.assertEqual(self.sc.post(f'/api/applications/{app_id}/withdraw').data['status'], 'withdrawn')
        r = self.sc.post(f"/api/jobs/{job['id']}/apply", {'cover_letter': 'رجعت'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Application.objects.get().status, 'new')

    def test_apply_needs_profile_headline(self):
        job = self.post_job(publish=True)
        newbie = make_user('0944000009', 'جديد')
        r = client_for(newbie).post(f"/api/jobs/{job['id']}/apply", {}, format='json')
        self.assertEqual(r.data['code'], 'profile_incomplete')

    def test_save_recommend_manage(self):
        job = self.post_job(publish=True)
        self.sc.post(f"/api/jobs/{job['id']}/save")
        self.assertTrue(self.sc.get(f"/api/jobs/{job['id']}").data['is_saved'])
        self.assertEqual(self.sc.get('/api/jobs/saved').data['count'], 1)
        self.sc.delete(f"/api/jobs/{job['id']}/save")
        self.assertEqual(self.sc.get('/api/jobs/saved').data['count'], 0)

        self.assertEqual(self.sc.get('/api/jobs/recommended').data['count'], 1)
        self.sc.post(f"/api/jobs/{job['id']}/apply", {}, format='json')
        self.assertEqual(self.sc.get('/api/jobs/recommended').data['count'], 0)  # applied already

        m = self.oc.get(f'/api/jobs/manage?company={self.company.id}').data['results'][0]
        self.assertEqual((m['applications_count'], m['new_count']), (1, 1))
        self.assertEqual(self.sc.get(f'/api/jobs/manage?company={self.company.id}').status_code, 403)

    def test_only_unused_drafts_can_be_deleted(self):
        job = self.post_job(publish=True)
        self.assertEqual(self.oc.delete(f"/api/jobs/{job['id']}").status_code, 400)
        draft = self.post_job()
        self.assertEqual(self.oc.delete(f"/api/jobs/{draft['id']}").status_code, 204)

    def test_notifications_endpoints(self):
        self.post_job(publish=True)
        self.assertEqual(self.sc.get('/api/notifications/unread').data['unread'], 1)
        self.assertEqual(self.sc.post('/api/notifications/read', {}, format='json').data['marked'], 1)
        self.assertEqual(self.sc.get('/api/notifications/unread').data['unread'], 0)
        self.assertEqual(self.sc.get('/api/notifications').data['count'], 1)
