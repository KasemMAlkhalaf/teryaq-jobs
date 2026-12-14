import io
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from apps.accounts.models import ApiToken
from apps.catalog.models import Category, City, Governorate, Skill
from apps.profiles.models import Company, CompanyMember, Profile

User = get_user_model()
PW = 'Strong-pass-123'


def make_user(phone='0944111222', name='تجربة'):
    return User.objects.create_user(phone, PW, name=name)


def client_for(user):
    c = APIClient()
    _, secret = ApiToken.issue(user)
    c.credentials(HTTP_AUTHORIZATION=f'Bearer {secret}')
    return c


class AuthTests(TestCase):
    def test_register_login_me_logout(self):
        c = APIClient()
        r = c.post('/api/auth/register', {'name': 'سامر', 'phone': '٠٩٤٤ ١١١ ٢٢٢', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['user']['phone'], '+963944111222')
        self.assertTrue(Profile.objects.filter(user__phone='+963944111222').exists())

        r = c.post('/api/auth/register', {'name': 'تاني', 'phone': '0944111222', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('phone', r.data)

        r = c.post('/api/auth/login', {'phone': '0944111222', 'password': 'wrong-pass'}, format='json')
        self.assertEqual(r.status_code, 400)
        r = c.post('/api/auth/login', {'phone': '+963 944 111 222', 'password': PW}, format='json')
        self.assertEqual(r.status_code, 200)
        token = r.data['token']
        self.assertEqual(ApiToken.objects.count(), 2)
        self.assertFalse(ApiToken.objects.filter(key_hash=token).exists())  # only the hash is stored

        c.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(c.get('/api/auth/me').data['name'], 'سامر')
        self.assertEqual(c.post('/api/auth/logout').status_code, 204)
        self.assertEqual(c.get('/api/auth/me').status_code, 401)

    def test_weak_password_and_bad_phone_rejected(self):
        c = APIClient()
        r = c.post('/api/auth/register', {'name': 'سامر', 'phone': '0944111222', 'password': '12345678'}, format='json')
        self.assertIn('password', r.data)
        r = c.post('/api/auth/register', {'name': 'سامر', 'phone': '12', 'password': PW}, format='json')
        self.assertIn('phone', r.data)

    def test_suspended_user_is_locked_out(self):
        u = make_user()
        c = client_for(u)
        u.is_active = False
        u.save()
        self.assertEqual(c.get('/api/auth/me').status_code, 401)

    def test_change_password_signs_out_other_sessions(self):
        u = make_user()
        c, other = client_for(u), client_for(u)
        r = c.post('/api/auth/password', {'old_password': PW, 'new_password': 'Another-pass-456'}, format='json')
        self.assertEqual(r.status_code, 204)
        self.assertEqual(c.get('/api/auth/me').status_code, 200)
        self.assertEqual(other.get('/api/auth/me').status_code, 401)


class CatalogTests(TestCase):
    def test_reference_data_is_loaded(self):
        self.assertEqual(Governorate.objects.count(), 14)
        self.assertTrue(City.objects.filter(name='جرمانا', governorate__slug='rif-dimashq').exists())
        for kind in ('job', 'trade', 'freelance'):
            self.assertTrue(Category.objects.filter(kind=kind).exists())
        c = APIClient()
        self.assertEqual(len(c.get('/api/locations').data), 14)
        trades = c.get('/api/categories?kind=trade').data
        self.assertTrue(trades and all(t['kind'] == 'trade' for t in trades))
        self.assertIn('Flutter', [s['name'] for s in c.get('/api/skills?q=flu').data])

    def test_load_catalog_is_idempotent(self):
        before = (Governorate.objects.count(), City.objects.count(), Category.objects.count())
        call_command('load_catalog', stdout=io.StringIO())
        self.assertEqual(before, (Governorate.objects.count(), City.objects.count(), Category.objects.count()))


class ProfileTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.c = client_for(self.user)
        self.damascus = City.objects.get(name='دمشق')
        self.plumbing = Category.objects.get(slug='plumbing')
        self.design = Category.objects.get(slug='graphic-design')

    def test_edit_profile_with_skills_and_categories(self):
        r = self.c.patch('/api/profile', {
            'headline': 'سبّاك', 'city_id': self.damascus.id, 'open_to_work': True,
            'skills': ['سباكة', 'مهارة  جديدة', 'سباكة'], 'category_ids': [self.plumbing.id],
        }, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['city']['governorate'], 'دمشق')
        self.assertEqual(sorted(r.data['skills']), sorted(['سباكة', 'مهارة جديدة']))
        self.assertFalse(Skill.objects.get(name='مهارة جديدة').is_approved)  # user-added waits for review
        self.assertGreater(r.data['completeness'], 0)

    def test_tradesperson_needs_location_inside_syria_and_a_trade(self):
        r = self.c.patch('/api/profile', {'is_tradesperson': True, 'category_ids': [self.plumbing.id]}, format='json')
        self.assertIn('lat', r.data)
        r = self.c.patch('/api/profile', {'is_tradesperson': True, 'lat': 48.85, 'lng': 2.35,
                                          'category_ids': [self.plumbing.id]}, format='json')
        self.assertIn('lat', r.data)
        r = self.c.patch('/api/profile', {'is_tradesperson': True, 'lat': 33.51, 'lng': 36.29,
                                          'category_ids': [self.design.id]}, format='json')
        self.assertIn('category_ids', r.data)
        r = self.c.patch('/api/profile', {'is_tradesperson': True, 'lat': 33.51234, 'lng': 36.29111,
                                          'category_ids': [self.plumbing.id]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)

        public = APIClient().get(f'/api/profiles/{self.user.id}').data
        self.assertEqual((public['lat'], public['lng']), (33.51, 36.29))  # rounded for privacy
        self.assertIsNone(public['phone'])  # hidden unless show_phone
        self.c.patch('/api/profile', {'show_phone': True}, format='json')
        self.assertEqual(APIClient().get(f'/api/profiles/{self.user.id}').data['phone'], self.user.phone)

    def test_experience_and_education(self):
        r = self.c.post('/api/profile/experiences', {
            'title': 'محاسب', 'company_name': 'شركة', 'start_date': '2020-01-01', 'end_date': '2019-01-01',
        }, format='json')
        self.assertIn('end_date', r.data)
        r = self.c.post('/api/profile/experiences', {
            'title': 'محاسب', 'company_name': 'شركة', 'start_date': '2020-01-01', 'city_id': self.damascus.id,
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        exp_id = r.data['id']
        r = self.c.post('/api/profile/educations', {'school': 'جامعة دمشق', 'degree': 'bachelor',
                                                    'start_year': 2014, 'end_year': 2018}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['degree_label'], 'إجازة جامعية')
        me = self.c.get('/api/profile').data
        self.assertEqual(len(me['experiences']), 1)
        self.assertEqual(len(me['educations']), 1)

        # someone else can neither see nor touch these rows
        other = client_for(make_user('0933000000', 'غريب'))
        self.assertEqual(other.patch(f'/api/profile/experiences/{exp_id}', {'title': 'x'}, format='json').status_code, 404)
        self.assertEqual(other.delete(f'/api/profile/experiences/{exp_id}').status_code, 404)
        self.assertEqual(self.c.delete(f'/api/profile/experiences/{exp_id}').status_code, 204)

    def test_photo_upload_and_remove(self):
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        buf = io.BytesIO()
        Image.new('RGB', (40, 40), 'green').save(buf, 'PNG')
        buf.name = 'me.png'
        buf.seek(0)
        with override_settings(MEDIA_ROOT=media):
            r = self.c.patch('/api/profile', {'photo': buf}, format='multipart')
            self.assertEqual(r.status_code, 200, r.data)
            self.assertTrue(r.data['photo'].startswith('http://testserver/media/profiles/'))
            r = self.c.patch('/api/profile', {'photo': None}, format='json')
            self.assertIsNone(r.data['photo'])

    def test_profile_needs_sign_in(self):
        self.assertEqual(APIClient().get('/api/profile').status_code, 401)


class CompanyTests(TestCase):
    def setUp(self):
        self.owner = make_user('0944000001', 'مالك')
        self.c = client_for(self.owner)
        self.recruiter = make_user('0944000002', 'موظفة توظيف')
        r = self.c.post('/api/companies', {'name': '  شركة   التجربة ', 'phone': '0112223344',
                                           'category_id': Category.objects.get(slug='it').id}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.company_id = r.data['id']

    def test_creator_becomes_owner_and_company_is_public(self):
        company = Company.objects.get(pk=self.company_id)
        self.assertEqual(company.name, 'شركة التجربة')
        self.assertFalse(company.is_verified)
        self.assertEqual(company.member(self.owner).role, 'owner')
        self.assertEqual(self.c.get('/api/companies/mine').data[0]['my_role'], 'owner')
        r = APIClient().get('/api/companies?q=التجربة')
        self.assertEqual(r.data['count'], 1)

    def test_cannot_verify_itself_or_use_a_trade_category(self):
        r = self.c.patch(f'/api/companies/{self.company_id}', {'is_verified': True}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Company.objects.get(pk=self.company_id).is_verified)
        r = self.c.patch(f'/api/companies/{self.company_id}',
                         {'category_id': Category.objects.get(slug='plumbing').id}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_members_flow(self):
        base = f'/api/companies/{self.company_id}/members'
        r = self.c.post(base, {'phone': '0999999999'}, format='json')
        self.assertIn('phone', r.data)  # no such account
        r = self.c.post(base, {'phone': '0944000002'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['role'], 'recruiter')
        member_id = r.data['id']

        rc = client_for(self.recruiter)
        self.assertEqual(len(rc.get(base).data), 2)  # recruiters see the team
        self.assertEqual(rc.patch(f'/api/companies/{self.company_id}', {'about': 'x'}, format='json').status_code, 403)
        self.assertEqual(rc.post(base, {'phone': '0944000001'}, format='json').status_code, 403)
        stranger = client_for(make_user('0944000003', 'غريب'))
        self.assertEqual(stranger.get(base).status_code, 403)

        owner_member = CompanyMember.objects.get(company_id=self.company_id, user=self.owner)
        r = self.c.delete(f'{base}/{owner_member.id}')
        self.assertEqual(r.status_code, 400)  # last owner stays
        r = self.c.patch(f'{base}/{owner_member.id}', {'role': 'recruiter'}, format='json')
        self.assertEqual(r.status_code, 400)

        self.assertEqual(self.c.patch(f'{base}/{member_id}', {'role': 'owner'}, format='json').status_code, 200)
        self.assertEqual(self.c.patch(f'{base}/{owner_member.id}', {'role': 'recruiter'}, format='json').status_code, 200)
        self.assertEqual(self.c.delete(f'{base}/{owner_member.id}').status_code, 204)  # leaves by themselves


class SeedTests(TestCase):
    def test_seed_and_clear(self):
        call_command('seed_demo', stdout=io.StringIO())
        call_command('seed_demo', stdout=io.StringIO())  # twice is fine
        self.assertEqual(User.objects.filter(phone__startswith='+96399900').count(), 8)
        self.assertEqual(Company.objects.count(), 3)
        admin = User.objects.get(phone='+963999000001')
        self.assertTrue(admin.is_superuser)
        r = APIClient().post('/api/auth/login', {'phone': '0999000004', 'password': 'Demo12345'}, format='json')
        self.assertEqual(r.status_code, 200)
        call_command('seed_demo', clear=True, stdout=io.StringIO())
        self.assertFalse(User.objects.filter(phone__startswith='+96399900').exists())
        self.assertEqual(Company.objects.count(), 0)
