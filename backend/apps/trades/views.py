from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category, City
from apps.notifications.models import notify
from apps.profiles.models import Profile
from apps.profiles.serializers import category_json, city_json, image_url

from .models import Quote, Review, ServiceRequest, box, distance_km, in_syria, pro_stats

MAX_NEARBY = 50
NOTIFY_PROS = 40


def person(user, request, *, phone=False):
    p = getattr(user, 'profile', None)
    return {'id': user.id, 'name': user.name, 'phone': user.phone if phone else None,
            'photo': image_url(request, p.photo) if p else None, 'headline': p.headline if p else ''}


def nearby_pros(lat, lng, category_id, radius_km, exclude_user=None):
    """Tradespeople offering this trade whose own service area covers the
    point and who are within `radius_km` of it, nearest first."""
    qs = Profile.objects.filter(is_tradesperson=True, user__is_active=True, categories=category_id,
                                **box(lat, lng, radius_km)).select_related('user', 'city__governorate')
    if exclude_user:
        qs = qs.exclude(user=exclude_user)
    found = []
    for p in qs.distinct():
        d = distance_km(lat, lng, p.lat, p.lng)
        if d <= radius_km and d <= p.service_radius_km:
            found.append((d, p))
    found.sort(key=lambda t: t[0])
    return found[:MAX_NEARBY]


class FloatParam:
    @staticmethod
    def get(params, name):
        try:
            return float(params.get(name))
        except (TypeError, ValueError):
            return None


class NearbyProsView(APIView):
    """GET /api/pros?lat=&lng=&category=&radius=15 — tradespeople near a point."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        p = request.query_params
        lat, lng = FloatParam.get(p, 'lat'), FloatParam.get(p, 'lng')
        if lat is None or lng is None or not in_syria(lat, lng):
            return Response({'detail': 'حدّد موقع جوّا سوريا.'}, status=status.HTTP_400_BAD_REQUEST)
        category = Category.objects.filter(pk=p.get('category') or 0, kind=Category.TRADE).first()
        if category is None:
            return Response({'category': ['اختار حرفة.']}, status=status.HTTP_400_BAD_REQUEST)
        radius = min(max(FloatParam.get(p, 'radius') or 15, 1), 50)
        found = nearby_pros(lat, lng, category.id, radius)
        stats = pro_stats([pr.user_id for _, pr in found])
        return Response([{
            **person(pr.user, request, phone=pr.show_phone),
            'city': city_json(pr.city), 'distance_km': round(d, 1),
            'lat': round(pr.lat, 2), 'lng': round(pr.lng, 2), **stats[pr.user_id],
        } for d, pr in found])


class ProReviewsView(APIView):
    """Public reviews of one tradesperson."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, user_id):
        reviews = Review.objects.filter(pro_id=user_id).select_related('customer', 'request__category')[:50]
        return Response({
            **pro_stats([user_id])[user_id],
            'items': [{'rating': r.rating, 'comment': r.comment, 'customer': r.customer.name.split()[0],
                         'category': r.request.category.name, 'created_at': r.created_at} for r in reviews],
        })


class RequestCreateSerializer(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(
        source='category', queryset=Category.objects.filter(kind=Category.TRADE, is_active=True))
    city_id = serializers.PrimaryKeyRelatedField(source='city', queryset=City.objects.all(), allow_null=True,
                                                 required=False)

    class Meta:
        model = ServiceRequest
        fields = ['category_id', 'title', 'description', 'city_id', 'lat', 'lng', 'address', 'when',
                  'preferred_date', 'budget', 'currency']

    def validate(self, attrs):
        if not in_syria(attrs['lat'], attrs['lng']):
            raise serializers.ValidationError({'lat': ['الموقع لازم يكون جوّا سوريا.']})
        if attrs.get('when') == ServiceRequest.When.SCHEDULED:
            when = attrs.get('preferred_date')
            if not when or when < timezone.now():
                raise serializers.ValidationError({'preferred_date': ['حدّد موعد بالمستقبل.']})
        return attrs


class QuoteSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Quote
        fields = ['id', 'price', 'currency', 'message', 'eta', 'status', 'status_label', 'created_at', 'updated_at']
        read_only_fields = ['status', 'created_at', 'updated_at']


def request_json(sr, request, viewer):
    """What `viewer` may see. The exact address and phone numbers only once a
    pro is chosen, and only between the customer and that pro."""
    is_customer = viewer and viewer.id == sr.customer_id
    is_pro = viewer and viewer.id == sr.pro_id
    linked = sr.status in (ServiceRequest.Status.ASSIGNED, ServiceRequest.Status.IN_PROGRESS,
                           ServiceRequest.Status.DONE)
    data = {
        'id': sr.id, 'title': sr.title, 'description': sr.description,
        'category': category_json(sr.category), 'city': city_json(sr.city),
        'when': sr.when, 'when_label': sr.get_when_display(), 'preferred_date': sr.preferred_date,
        'budget': sr.budget, 'currency': sr.currency, 'status': sr.status, 'status_label': sr.get_status_display(),
        'created_at': sr.created_at, 'assigned_at': sr.assigned_at, 'done_at': sr.done_at,
        'customer': person(sr.customer, request, phone=linked and is_pro),
        'lat': sr.lat if (is_customer or (is_pro and linked)) else round(sr.lat, 2),
        'lng': sr.lng if (is_customer or (is_pro and linked)) else round(sr.lng, 2),
        'address': sr.address if (is_customer or (is_pro and linked)) else None,
        'is_mine': bool(is_customer),
    }
    if sr.pro_id:
        data['pro'] = {**person(sr.pro, request, phone=linked and is_customer), **pro_stats([sr.pro_id])[sr.pro_id]}
    if sr.accepted_quote_id:
        data['accepted_quote'] = QuoteSerializer(sr.accepted_quote).data
    if is_customer:
        quotes = sr.quotes.exclude(status=Quote.Status.WITHDRAWN).select_related('pro__profile')
        stats = pro_stats([q.pro_id for q in quotes])
        data['quotes'] = [{**QuoteSerializer(q).data, 'pro': {**person(q.pro, request), **stats[q.pro_id]}}
                          for q in quotes]
        data['cancel_reason'] = sr.cancel_reason
    elif viewer:
        mine = sr.quotes.filter(pro=viewer).first()
        data['my_quote'] = QuoteSerializer(mine).data if mine else None
        pro_profile = Profile.objects.filter(user=viewer, is_tradesperson=True).first()
        if pro_profile and pro_profile.lat is not None:
            data['distance_km'] = round(distance_km(pro_profile.lat, pro_profile.lng, sr.lat, sr.lng), 1)
    review = getattr(sr, 'review', None) if sr.status == ServiceRequest.Status.DONE else None
    data['review'] = {'rating': review.rating, 'comment': review.comment} if review else None
    return data


class ServiceRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                            viewsets.GenericViewSet):
    """GET /requests: mine as a customer (?status=). POST: ask for a service.
    GET /requests/available: open requests near me as a pro.
    GET /requests/working: requests I was chosen for."""

    def base(self):
        return ServiceRequest.objects.select_related(
            'customer__profile', 'pro__profile', 'category', 'city__governorate', 'accepted_quote')

    def get_queryset(self):
        return self.base().filter(customer=self.request.user)

    def _page(self, qs):
        page = self.paginate_queryset(qs)
        return self.get_paginated_response([request_json(sr, self.request, self.request.user) for sr in page])

    def list(self, request):
        qs = self.get_queryset()
        if request.query_params.get('status'):
            qs = qs.filter(status=request.query_params['status'])
        return self._page(qs)

    def create(self, request):
        if self.get_queryset().filter(status=ServiceRequest.Status.OPEN).count() >= 10:
            return Response({'detail': 'عندك 10 طلبات مفتوحة. سكّر شي واحد أول.'}, status=status.HTTP_400_BAD_REQUEST)
        s = RequestCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        sr = s.save(customer=request.user)
        for _, p in nearby_pros(sr.lat, sr.lng, sr.category_id, 50, exclude_user=request.user)[:NOTIFY_PROS]:
            notify(p.user, 'new_service_request', f'طلب {sr.category.name} قريب منك', sr.title, ('request', sr.id))
        return Response(request_json(sr, request, request.user), status=status.HTTP_201_CREATED)

    def _get(self, pk):
        return get_object_or_404(self.base(), pk=pk)

    def _can_view(self, sr, user):
        if user.id in (sr.customer_id, sr.pro_id) or sr.quotes.filter(pro=user).exists():
            return True
        if sr.status != ServiceRequest.Status.OPEN:
            return False
        p = Profile.objects.filter(user=user, is_tradesperson=True, categories=sr.category_id).first()
        return bool(p and p.lat is not None and distance_km(p.lat, p.lng, sr.lat, sr.lng) <= p.service_radius_km)

    def retrieve(self, request, pk=None):
        sr = self._get(pk)
        if not self._can_view(sr, request.user):
            return Response({'detail': 'الطلب مو موجود.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(request_json(sr, request, request.user))

    @action(detail=False, methods=['get'])
    def available(self, request):
        p = Profile.objects.filter(user=request.user, is_tradesperson=True).first()
        if p is None or p.lat is None:
            return Response({'detail': 'فعّل "حرفي" بملفك وحدّد موقعك أول.', 'code': 'not_tradesperson'},
                            status=status.HTTP_400_BAD_REQUEST)
        trades = list(p.categories.filter(kind=Category.TRADE).values_list('id', flat=True))
        qs = self.base().filter(status=ServiceRequest.Status.OPEN, category_id__in=trades,
                                **box(p.lat, p.lng, p.service_radius_km)).exclude(customer=request.user)
        near = [sr for sr in qs[:500] if distance_km(p.lat, p.lng, sr.lat, sr.lng) <= p.service_radius_km]
        return self._page(near)

    @action(detail=False, methods=['get'])
    def working(self, request):
        qs = self.base().filter(pro=request.user)
        if request.query_params.get('status'):
            qs = qs.filter(status=request.query_params['status'])
        return self._page(qs)

    @action(detail=True, methods=['post'])
    def quote(self, request, pk=None):
        """A pro sends (or updates) a price."""
        sr = self._get(pk)
        if sr.customer_id == request.user.id:
            return Response({'detail': 'ما بتقدر تبعت عرض على طلبك.'}, status=status.HTTP_400_BAD_REQUEST)
        if sr.status != ServiceRequest.Status.OPEN:
            return Response({'detail': 'الطلب ما عاد يستقبل عروض.'}, status=status.HTTP_400_BAD_REQUEST)
        if not self._can_view(sr, request.user) or not Profile.objects.filter(
                user=request.user, is_tradesperson=True, categories=sr.category_id).exists():
            raise PermissionDenied('هالطلب مو ضمن حرفتك أو منطقتك.')
        s = QuoteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if s.validated_data['price'] < 1:
            return Response({'price': ['اكتب سعر.']}, status=status.HTTP_400_BAD_REQUEST)
        q, created = Quote.objects.update_or_create(
            request=sr, pro=request.user, defaults={**s.validated_data, 'status': Quote.Status.PENDING})
        if created:
            notify(sr.customer, 'new_quote', f'عرض سعر جديد على "{sr.title}"',
                   f'{request.user.name}: {q.price:,} {q.get_currency_display()}', ('request', sr.id))
        return Response(QuoteSerializer(q).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='withdraw-quote')
    def withdraw_quote(self, request, pk=None):
        sr = self._get(pk)
        q = sr.quotes.filter(pro=request.user, status=Quote.Status.PENDING).first()
        if q is None:
            return Response({'detail': 'ما عندك عرض معلّق عهالطلب.'}, status=status.HTTP_400_BAD_REQUEST)
        q.status = Quote.Status.WITHDRAWN
        q.save(update_fields=['status', 'updated_at'])
        return Response(QuoteSerializer(q).data)

    def _customer(self, pk):
        sr = self._get(pk)
        if sr.customer_id != self.request.user.id:
            raise PermissionDenied('هالطلب مو إلك.')
        return sr

    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        """The customer picks a quote: {"quote_id": N}. The others are declined."""
        with transaction.atomic():
            sr = ServiceRequest.objects.select_for_update().get(pk=self._customer(pk).pk)
            if sr.status != ServiceRequest.Status.OPEN:
                return Response({'detail': 'اخترت حرفي من قبل.'}, status=status.HTTP_400_BAD_REQUEST)
            q = sr.quotes.filter(pk=request.data.get('quote_id') or 0, status=Quote.Status.PENDING).first()
            if q is None:
                return Response({'quote_id': ['العرض مو موجود أو انسحب.']}, status=status.HTTP_400_BAD_REQUEST)
            q.status = Quote.Status.ACCEPTED
            q.save(update_fields=['status', 'updated_at'])
            others = list(sr.quotes.filter(status=Quote.Status.PENDING).exclude(pk=q.pk).select_related('pro'))
            sr.quotes.filter(pk__in=[o.pk for o in others]).update(status=Quote.Status.REJECTED)
            sr.status, sr.pro, sr.accepted_quote, sr.assigned_at = (
                ServiceRequest.Status.ASSIGNED, q.pro, q, timezone.now())
            sr.save()
        notify(q.pro, 'quote_accepted', f'انقبل عرضك على "{sr.title}"', 'تواصل مع الزبون من صفحة الطلب.',
               ('request', sr.id))
        for o in others:
            notify(o.pro, 'quote_rejected', f'الزبون اختار حرفي تاني لـ "{sr.title}"', '', ('request', sr.id))
        return Response(request_json(self._get(pk), request, request.user))

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        sr = self._get(pk)
        if sr.pro_id != request.user.id or sr.status != ServiceRequest.Status.ASSIGNED:
            return Response({'detail': 'ما بتقدر تبلّش هالشغل.'}, status=status.HTTP_400_BAD_REQUEST)
        sr.status = ServiceRequest.Status.IN_PROGRESS
        sr.save(update_fields=['status'])
        notify(sr.customer, 'work_started', f'الحرفي بلّش بـ "{sr.title}"', sr.pro.name, ('request', sr.id))
        return Response(request_json(sr, request, request.user))

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """The customer confirms the work is done."""
        sr = self._customer(pk)
        if sr.status not in (ServiceRequest.Status.ASSIGNED, ServiceRequest.Status.IN_PROGRESS):
            return Response({'detail': 'الطلب مو بمرحلة تسليم.'}, status=status.HTTP_400_BAD_REQUEST)
        sr.status, sr.done_at = ServiceRequest.Status.DONE, timezone.now()
        sr.save(update_fields=['status', 'done_at'])
        notify(sr.pro, 'work_done', f'الزبون أكّد انتهاء "{sr.title}"', 'يعطيك العافية!', ('request', sr.id))
        return Response(request_json(sr, request, request.user))

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        sr = self._customer(pk)
        if sr.status not in (ServiceRequest.Status.OPEN, ServiceRequest.Status.ASSIGNED):
            return Response({'detail': 'ما بتقدر تلغي طلب بلّش فيه الشغل أو خلص.'}, status=status.HTTP_400_BAD_REQUEST)
        sr.status, sr.cancel_reason = ServiceRequest.Status.CANCELLED, str(request.data.get('reason', ''))[:250]
        sr.save(update_fields=['status', 'cancel_reason'])
        sr.quotes.filter(status=Quote.Status.PENDING).update(status=Quote.Status.REJECTED)
        if sr.pro_id:
            notify(sr.pro, 'request_cancelled', f'الزبون لغى "{sr.title}"', sr.cancel_reason, ('request', sr.id))
        return Response(request_json(sr, request, request.user))

    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):
        sr = self._customer(pk)
        if sr.status != ServiceRequest.Status.DONE:
            return Response({'detail': 'بتقيّم بعد ما يخلص الشغل.'}, status=status.HTTP_400_BAD_REQUEST)
        if Review.objects.filter(request=sr).exists():
            return Response({'detail': 'قيّمت هالشغل من قبل.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            rating = int(request.data.get('rating'))
        except (TypeError, ValueError):
            rating = 0
        if not 1 <= rating <= 5:
            return Response({'rating': ['التقييم من 1 لـ 5.']}, status=status.HTTP_400_BAD_REQUEST)
        Review.objects.create(request=sr, pro=sr.pro, customer=request.user, rating=rating,
                              comment=str(request.data.get('comment', ''))[:600])
        notify(sr.pro, 'new_review', f'تقييم جديد: {"★" * rating}', sr.title, ('request', sr.id))
        sr.refresh_from_db()
        return Response(request_json(sr, request, request.user), status=status.HTTP_201_CREATED)
