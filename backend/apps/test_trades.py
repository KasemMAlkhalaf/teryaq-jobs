from django.test import TestCase
from rest_framework.test import APIClient

from apps.catalog.models import Category
from apps.notifications.models import Notification
from apps.profiles.models import Profile
from apps.tests import client_for, make_user
from apps.trades.models import Quote, ServiceRequest, distance_km

HOME = (33.5138, 36.2765)          # central Damascus
NEAR = (33.5200, 36.2900)          # ~1.4 km away
JARAMANA = (33.4876, 36.3524)      # ~7.6 km away
ALEPPO = (36.2021, 37.1343)


def make_pro(phone, name, loc, trades, radius=10):
    u = make_user(phone, name)
    p = Profile.objects.create(user=u, headline=name, is_tradesperson=True, lat=loc[0], lng=loc[1],
                               service_radius_km=radius)
    p.categories.set(Category.objects.filter(slug__in=trades))
    return u


class TradesTests(TestCase):
    def setUp(self):
        self.plumbing = Category.objects.get(slug='plumbing')
        self.customer = make_user('0944000001', 'زبون')
        self.cc = client_for(self.customer)
        self.near_pro = make_pro('0944000002', 'سبّاك قريب', NEAR, ['plumbing'])
        self.far_pro = make_pro('0944000003', 'سبّاك جرمانا', JARAMANA, ['plumbing'], radius=5)
        self.aleppo_pro = make_pro('0944000004', 'سبّاك حلب', ALEPPO, ['plumbing'], radius=50)
        self.electrician = make_pro('0944000005', 'كهربجي', NEAR, ['electrical'])

    def new_request(self, **extra):
        data = {'category_id': self.plumbing.id, 'title': 'تسريب بالمطبخ', 'lat': HOME[0], 'lng': HOME[1],
                'address': 'المزرعة، بناية 4، طابق 2', **extra}
        r = self.cc.post('/api/requests', data, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        return r.data

    def test_distance(self):
        self.assertAlmostEqual(distance_km(*HOME, *JARAMANA), 7.6, delta=0.5)

    def test_nearby_respects_trade_radius_and_pro_service_area(self):
        anon = APIClient()
        r = anon.get(f'/api/pros?lat={HOME[0]}&lng={HOME[1]}&category={self.plumbing.id}&radius=20')
        names = [p['name'] for p in r.data]
        # Jaramana pro is 7.6 km away but only serves 5 km; the electrician has another trade.
        self.assertEqual(names, ['سبّاك قريب'])
        self.assertIsNone(r.data[0]['phone'])
        self.assertEqual(anon.get('/api/pros?lat=48&lng=2&category=1').status_code, 400)

    def test_request_notifies_only_matching_pros_and_hides_address(self):
        sr = self.new_request()
        notified = set(Notification.objects.filter(kind='new_service_request').values_list('user__name', flat=True))
        self.assertEqual(notified, {'سبّاك قريب'})

        pc = client_for(self.near_pro)
        avail = pc.get('/api/requests/available').data
        self.assertEqual(avail['count'], 1)
        seen = pc.get(f"/api/requests/{sr['id']}").data
        self.assertIsNone(seen['address'])
        self.assertIsNone(seen['customer']['phone'])
        self.assertEqual(seen['lat'], round(HOME[0], 2))
        self.assertEqual(client_for(self.far_pro).get(f"/api/requests/{sr['id']}").status_code, 404)
        self.assertEqual(client_for(self.far_pro).get('/api/requests/available').data['count'], 0)

    def test_full_flow_quote_accept_start_complete_review(self):
        sr = self.new_request()
        pc = client_for(self.near_pro)
        r = pc.post(f"/api/requests/{sr['id']}/quote", {'price': 50000, 'eta': 'اليوم العصر'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = pc.post(f"/api/requests/{sr['id']}/quote", {'price': 45000}, format='json')
        self.assertEqual(r.status_code, 200)  # updated, not duplicated
        self.assertEqual(Quote.objects.count(), 1)
        self.assertEqual(client_for(self.far_pro).post(f"/api/requests/{sr['id']}/quote", {'price': 1},
                                                       format='json').status_code, 403)
        self.assertEqual(client_for(self.electrician).post(f"/api/requests/{sr['id']}/quote", {'price': 1},
                                                           format='json').status_code, 403)

        mine = self.cc.get(f"/api/requests/{sr['id']}").data
        self.assertEqual(mine['quotes'][0]['price'], 45000)
        quote_id = mine['quotes'][0]['id']
        self.assertEqual(pc.post(f"/api/requests/{sr['id']}/accept", {'quote_id': quote_id},
                                 format='json').status_code, 403)
        r = self.cc.post(f"/api/requests/{sr['id']}/accept", {'quote_id': quote_id}, format='json')
        self.assertEqual(r.data['status'], 'assigned')
        self.assertEqual(r.data['pro']['phone'], self.near_pro.phone)  # customer can now call the pro

        seen = pc.get(f"/api/requests/{sr['id']}").data
        self.assertEqual(seen['address'], 'المزرعة، بناية 4، طابق 2')
        self.assertEqual(seen['customer']['phone'], self.customer.phone)
        self.assertEqual(pc.get('/api/requests/working').data['count'], 1)

        self.assertEqual(pc.post(f"/api/requests/{sr['id']}/start").data['status'], 'in_progress')
        self.assertEqual(self.cc.post(f"/api/requests/{sr['id']}/cancel").status_code, 400)
        self.assertEqual(self.cc.post(f"/api/requests/{sr['id']}/review", {'rating': 5}).status_code, 400)
        self.assertEqual(self.cc.post(f"/api/requests/{sr['id']}/complete").data['status'], 'done')
        r = self.cc.post(f"/api/requests/{sr['id']}/review", {'rating': 5, 'comment': 'ممتاز'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.cc.post(f"/api/requests/{sr['id']}/review", {'rating': 4}).status_code, 400)

        stats = APIClient().get(f'/api/pros/{self.near_pro.id}/reviews').data
        self.assertEqual((stats['rating'], stats['reviews'], stats['done']), (5.0, 1, 1))
        listed = APIClient().get(f'/api/pros?lat={HOME[0]}&lng={HOME[1]}&category={self.plumbing.id}').data
        self.assertEqual(listed[0]['rating'], 5.0)

    def test_accepting_declines_other_quotes(self):
        other = make_pro('0944000006', 'سبّاك تاني', HOME, ['plumbing'])
        sr = self.new_request()
        client_for(self.near_pro).post(f"/api/requests/{sr['id']}/quote", {'price': 100}, format='json')
        client_for(other).post(f"/api/requests/{sr['id']}/quote", {'price': 90}, format='json')
        q = Quote.objects.get(pro=self.near_pro)
        self.cc.post(f"/api/requests/{sr['id']}/accept", {'quote_id': q.id}, format='json')
        self.assertEqual(Quote.objects.get(pro=other).status, 'rejected')
        self.assertTrue(Notification.objects.filter(user=other, kind='quote_rejected').exists())
        r = client_for(other).post(f"/api/requests/{sr['id']}/quote", {'price': 80}, format='json')
        self.assertEqual(r.status_code, 400)  # closed for quotes

    def test_validation(self):
        r = self.cc.post('/api/requests', {'category_id': self.plumbing.id, 'title': 'x', 'lat': 48, 'lng': 2},
                         format='json')
        self.assertIn('lat', r.data)
        r = self.cc.post('/api/requests', {'category_id': Category.objects.get(slug='it').id, 'title': 'x',
                                           'lat': HOME[0], 'lng': HOME[1]}, format='json')
        self.assertIn('category_id', r.data)
        r = self.cc.post('/api/requests', {'category_id': self.plumbing.id, 'title': 'x', 'lat': HOME[0],
                                           'lng': HOME[1], 'when': 'scheduled'}, format='json')
        self.assertIn('preferred_date', r.data)
        self.assertEqual(self.cc.post(f"/api/requests/{self.new_request()['id']}/quote", {'price': 5},
                                      format='json').status_code, 400)  # own request

    def test_cancel_open_request(self):
        sr = self.new_request()
        client_for(self.near_pro).post(f"/api/requests/{sr['id']}/quote", {'price': 100}, format='json')
        r = self.cc.post(f"/api/requests/{sr['id']}/cancel", {'reason': 'انحلّت'}, format='json')
        self.assertEqual(r.data['status'], 'cancelled')
        self.assertEqual(Quote.objects.get().status, 'rejected')
        self.assertEqual(ServiceRequest.objects.get().cancel_reason, 'انحلّت')
