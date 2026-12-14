import json

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.catalog.models import Category
from apps.freelance import bank
from apps.freelance.models import Milestone, Payout, Project, Proposal
from apps.notifications.models import Notification
from apps.profiles.models import Profile
from apps.tests import client_for, make_user

SECRET = 'whsec_test'


class FakeBank:
    """Stands in for Teryaq Bank's merchant API."""

    def __init__(self):
        self.intents, self.refunds, self.calls, self.n = {}, [], [], 0

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, body))
        path = url.split('/merchant-api/')[1]
        if method == 'POST' and path == 'payments':
            self.n += 1
            iid = f'pi_{self.n}'
            self.intents[iid] = {'id': iid, 'status': 'pending', 'amount_minor': body['amount_minor'],
                                 'qr_payload': f'teryaqpay://pay/{iid}'}
            return 201, {'data': self.intents[iid]}
        if method == 'GET' and path.startswith('payments/'):
            return 200, {'data': self.intents[path.split('/')[1]]}
        if method == 'POST' and path.endswith('/refunds'):
            self.refunds.append((path.split('/')[1], body['amount_minor']))
            return 201, {'data': {'id': 're_1'}}
        if method == 'POST' and path.endswith('/cancel'):
            return 200, {'data': {}}
        return 404, {}


@override_settings(TERYAQ_BANK_API_KEY='key.secret', TERYAQ_BANK_WEBHOOK_SECRET=SECRET, TERYAQ_BANK_FAKE=False,
                   JOBS_FREELANCE_FEE_PERCENT=10)
class FreelanceTests(TestCase):
    def setUp(self):
        self.fake = FakeBank()
        self._orig, bank.transport = bank.transport, self.fake
        self.addCleanup(setattr, bank, 'transport', self._orig)

        self.design = Category.objects.get(slug='graphic-design')
        self.client_user = make_user('0944000001', 'صاحب مشروع')
        self.cc = client_for(self.client_user)
        self.freelancer = make_user('0944000002', 'مصممة')
        Profile.objects.create(user=self.freelancer, headline='مصممة', is_freelancer=True)
        self.fc = client_for(self.freelancer)
        self.other = make_user('0944000003', 'مصمم تاني')
        Profile.objects.create(user=self.other, headline='مصمم', is_freelancer=True)

    def project(self):
        r = self.cc.post('/api/projects', {'title': 'شعار لمطعم', 'description': 'بدنا شعار وهوية',
                                           'category_id': self.design.id, 'budget_min': 200000,
                                           'budget_max': 500000, 'duration_days': 7, 'skills': ['Illustrator']},
                         format='json')
        self.assertEqual(r.status_code, 201, r.data)
        return r.data['id']

    def hire(self, pid, amount=300000):
        r = self.fc.post(f'/api/projects/{pid}/propose', {'amount': amount, 'days': 5, 'cover_letter': 'جاهزة'},
                         format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.cc.post(f'/api/projects/{pid}/hire', {'proposal_id': r.data['id']}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        return r.data['milestones'][0]['id']

    def webhook(self, intent_id, kind='payment.succeeded', amount_minor=None, secret=SECRET):
        body = json.dumps({'type': kind, 'data': {'id': intent_id, 'amount_minor': amount_minor}}).encode()
        return APIClient().post('/api/bank/webhook', body, content_type='application/json',
                                HTTP_TERYAQ_SIGNATURE=bank.sign(body, secret))

    def test_proposals_and_hiring(self):
        pid = self.project()
        self.assertEqual(APIClient().get('/api/projects?q=شعار').data['count'], 1)
        r = self.cc.post(f'/api/projects/{pid}/propose', {'amount': 5000, 'days': 1, 'cover_letter': 'x'},
                         format='json')
        self.assertEqual(r.status_code, 400)  # own project
        newbie = client_for(make_user('0944000009', 'مو مستقل'))
        self.assertEqual(newbie.post(f'/api/projects/{pid}/propose', {'amount': 5000, 'days': 1, 'cover_letter': 'x'},
                                     format='json').data['code'], 'not_freelancer')
        client_for(self.other).post(f'/api/projects/{pid}/propose', {'amount': 250000, 'days': 6,
                                                                     'cover_letter': 'أنا'}, format='json')
        self.assertEqual(self.fc.get(f'/api/projects/{pid}/proposals').status_code, 403)
        self.assertEqual(len(self.cc.get(f'/api/projects/{pid}/proposals').data), 1)

        ms_id = self.hire(pid)
        self.assertEqual(Project.objects.get().status, 'in_progress')
        self.assertEqual(Proposal.objects.get(freelancer=self.other).status, 'rejected')
        self.assertEqual(Milestone.objects.get(pk=ms_id).amount, 300000)
        self.assertEqual(APIClient().get('/api/projects').data['count'], 0)
        self.assertEqual(APIClient().get(f'/api/projects/{pid}').status_code, 404)  # private once started
        self.assertEqual(client_for(self.other).get(f'/api/projects/{pid}').status_code, 404)
        detail = self.fc.get(f'/api/projects/{pid}').data
        self.assertEqual(detail['contact_phone'], self.client_user.phone)

    def test_escrow_fund_webhook_submit_approve(self):
        pid = self.project()
        ms = self.hire(pid)
        self.assertEqual(self.fc.post(f'/api/milestones/{ms}/fund').status_code, 403)
        r = self.cc.post(f'/api/milestones/{ms}/fund')
        self.assertEqual(r.data['status'], 'awaiting_payment')
        self.assertEqual(r.data['pay_link'], 'teryaqpay://pay/pi_1')
        self.assertEqual(self.fake.intents['pi_1']['amount_minor'], 30000000)
        self.assertEqual(self.cc.post(f'/api/milestones/{ms}/fund').data['pay_link'], 'teryaqpay://pay/pi_1')
        self.assertEqual(len(self.fake.intents), 1)  # same link, no second intent

        self.assertEqual(self.fc.post(f'/api/milestones/{ms}/submit', {'note': 'x'}).status_code, 400)
        self.assertEqual(self.webhook('pi_1', secret='wrong').status_code, 400)
        self.assertEqual(self.webhook('pi_1', amount_minor=1).status_code, 200)
        self.assertEqual(Milestone.objects.get(pk=ms).status, 'awaiting_payment')  # wrong amount ignored
        self.webhook('pi_1', amount_minor=30000000)
        self.assertEqual(Milestone.objects.get(pk=ms).status, 'funded')
        self.assertTrue(Notification.objects.filter(user=self.freelancer, kind='milestone_funded').exists())

        r = self.fc.post(f'/api/milestones/{ms}/submit', {'note': 'الشعار جاهز', 'link': 'ftp://x'}, format='json')
        self.assertIn('link', r.data)
        r = self.fc.post(f'/api/milestones/{ms}/submit', {'note': 'الشعار جاهز',
                                                          'link': 'https://drive.example/x'}, format='json')
        self.assertEqual(r.data['status'], 'submitted')
        r = self.cc.post(f'/api/milestones/{ms}/revise', {'note': 'غيّر اللون'}, format='json')
        self.assertEqual(r.data['status'], 'funded')
        self.fc.post(f'/api/milestones/{ms}/submit', {'note': 'عدّلت'}, format='json')
        self.assertEqual(self.fc.post(f'/api/milestones/{ms}/approve').status_code, 403)
        self.assertEqual(self.cc.post(f'/api/milestones/{ms}/approve').data['status'], 'released')

        payout = Payout.objects.get()
        self.assertEqual((payout.gross, payout.fee, payout.net, payout.status), (300000, 30000, 270000, 'owed'))
        self.assertEqual(self.fc.get('/api/payouts/mine').data['owed'], 270000)

        r = self.cc.post(f'/api/projects/{pid}/complete')
        self.assertEqual(r.data['status'], 'completed')
        r = self.cc.post(f'/api/projects/{pid}/review', {'rating': 5, 'comment': 'رائعة'}, format='json')
        self.assertEqual(r.status_code, 201)
        stats = APIClient().get(f'/api/freelancers/{self.freelancer.id}/reviews').data
        self.assertEqual((stats['rating'], stats['completed']), (5.0, 1))

    def test_refresh_polls_bank_when_webhook_is_late(self):
        ms = self.hire(self.project())
        self.cc.post(f'/api/milestones/{ms}/fund')
        self.fake.intents['pi_1']['status'] = 'succeeded'
        self.assertEqual(self.cc.post(f'/api/milestones/{ms}/refresh').data['status'], 'funded')

    def test_expired_payment_can_be_paid_again(self):
        ms = self.hire(self.project())
        self.cc.post(f'/api/milestones/{ms}/fund')
        self.webhook('pi_1', 'payment.expired')
        self.assertEqual(Milestone.objects.get(pk=ms).status, 'pending')
        self.assertEqual(self.cc.post(f'/api/milestones/{ms}/fund').data['pay_link'], 'teryaqpay://pay/pi_2')

    def test_refund_before_delivery_and_dispute_after(self):
        pid = self.project()
        ms = self.hire(pid)
        self.cc.post(f'/api/milestones/{ms}/fund')
        self.webhook('pi_1')
        r = self.cc.post(f'/api/milestones/{ms}/refund', {'reason': 'غيّرت رأيي'}, format='json')
        self.assertEqual(r.data['status'], 'refunded')
        self.assertEqual(self.fake.refunds, [('pi_1', 30000000)])

        r = self.cc.post(f'/api/projects/{pid}/milestones', {'title': 'المرحلة 2', 'amount': 100000}, format='json')
        ms2 = r.data['milestones'][-1]['id']
        self.cc.post(f'/api/milestones/{ms2}/fund')
        self.webhook('pi_2')
        self.fc.post(f'/api/milestones/{ms2}/submit', {'note': 'سلّمت'}, format='json')
        self.assertEqual(self.cc.post(f'/api/milestones/{ms2}/refund').status_code, 400)  # delivered: no self-refund
        r = self.fc.post(f'/api/milestones/{ms2}/dispute', {'reason': 'ما عم يرد'}, format='json')
        self.assertEqual(r.data['status'], 'disputed')
        self.assertEqual(self.cc.post(f'/api/projects/{pid}/cancel').status_code, 400)  # money still held

        from apps.freelance import escrow
        escrow.release(Milestone.objects.get(pk=ms2), by_staff=True)
        self.assertEqual(Payout.objects.get().net, 90000)

    def test_cancel_unpaid_milestone_and_project(self):
        pid = self.project()
        ms = self.hire(pid)
        self.cc.post(f'/api/milestones/{ms}/fund')
        self.assertEqual(self.cc.post(f'/api/projects/{pid}/cancel').status_code, 400)  # awaiting payment
        self.assertEqual(self.cc.post(f'/api/milestones/{ms}/cancel').data['status'], 'cancelled')
        self.webhook('pi_1')  # a late success on a cancelled milestone is ignored
        self.assertEqual(Milestone.objects.get(pk=ms).status, 'cancelled')
        self.assertEqual(self.cc.post(f'/api/projects/{pid}/cancel').data['status'], 'cancelled')

    def test_bank_down(self):
        ms = self.hire(self.project())

        def down(*a):
            raise OSError('no route')
        bank.transport = down
        r = self.cc.post(f'/api/milestones/{ms}/fund')
        self.assertEqual(r.status_code, 400)
        self.assertIn('ترياق بنك', r.data['detail'])
        self.assertEqual(Milestone.objects.get(pk=ms).status, 'pending')

    @override_settings(TERYAQ_BANK_FAKE=True)
    def test_demo_mode_funds_without_a_bank(self):
        ms = self.hire(self.project())
        self.assertEqual(self.cc.post(f'/api/milestones/{ms}/fund').data['status'], 'funded')
        self.assertEqual(self.fake.calls, [])
