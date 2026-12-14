import json

from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category, Skill
from apps.notifications.models import notify
from apps.profiles.models import Profile
from apps.profiles.serializers import SkillNamesField, category_json, image_url

from . import bank, escrow
from .models import FreelanceReview, Milestone, Payout, Project, Proposal


def freelancer_stats(user_ids):
    stats = {uid: {'rating': None, 'reviews': 0, 'completed': 0} for uid in user_ids}
    for r in FreelanceReview.objects.filter(freelancer_id__in=user_ids).values('freelancer_id').annotate(
            a=Avg('rating'), n=Count('id')):
        stats[r['freelancer_id']].update(rating=round(r['a'], 1), reviews=r['n'])
    for r in Project.objects.filter(freelancer_id__in=user_ids, status=Project.Status.COMPLETED).values(
            'freelancer_id').annotate(n=Count('id')):
        stats[r['freelancer_id']]['completed'] = r['n']
    return stats


def person(user, request):
    p = getattr(user, 'profile', None)
    return {'id': user.id, 'name': user.name, 'headline': p.headline if p else '',
            'photo': image_url(request, p.photo) if p else None}


class ProjectSerializer(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(
        source='category', queryset=Category.objects.filter(kind=Category.FREELANCE, is_active=True))
    category = serializers.SerializerMethodField()
    skills = SkillNamesField(child=serializers.CharField(max_length=60), required=False, max_length=15)
    status_label = serializers.CharField(source='get_status_display', read_only=True)
    client = serializers.SerializerMethodField()
    proposals_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = ['id', 'title', 'description', 'category_id', 'category', 'skills', 'budget_min', 'budget_max',
                  'duration_days', 'status', 'status_label', 'client', 'proposals_count', 'created_at',
                  'hired_at', 'completed_at']
        read_only_fields = ['status', 'created_at', 'hired_at', 'completed_at']

    def get_category(self, obj):
        return category_json(obj.category)

    def get_client(self, obj):
        return person(obj.client, self.context.get('request'))

    def get_proposals_count(self, obj):
        return obj.proposals.exclude(status=Proposal.Status.WITHDRAWN).count()

    def validate(self, attrs):
        lo = attrs.get('budget_min', getattr(self.instance, 'budget_min', None))
        hi = attrs.get('budget_max', getattr(self.instance, 'budget_max', None))
        if lo is not None and lo < 1000:
            raise serializers.ValidationError({'budget_min': ['أقل ميزانية 1,000 ل.س.']})
        if lo and hi and hi < lo:
            raise serializers.ValidationError({'budget_max': ['الحد الأعلى أقل من الأدنى.']})
        return attrs

    def _skills(self, project, names):
        if names is not None:
            project.skills.set({s.id: s for s in (Skill.from_name(n) for n in names) if s}.values())

    def create(self, validated_data):
        names = validated_data.pop('skills', None)
        project = Project.objects.create(client=self.context['request'].user, **validated_data)
        self._skills(project, names)
        return project

    def update(self, instance, validated_data):
        names = validated_data.pop('skills', None)
        instance = super().update(instance, validated_data)
        self._skills(instance, names)
        return instance


class ProposalSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Proposal
        fields = ['id', 'amount', 'days', 'cover_letter', 'status', 'status_label', 'created_at', 'updated_at']
        read_only_fields = ['status', 'created_at', 'updated_at']

    def validate_amount(self, v):
        if v < 1000:
            raise serializers.ValidationError('أقل مبلغ 1,000 ل.س.')
        return v


class MilestoneSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Milestone
        fields = ['id', 'title', 'amount', 'order', 'due_date', 'status', 'status_label', 'pay_link', 'funded_at',
                  'delivery_note', 'delivery_link', 'submitted_at', 'revision_note', 'dispute_reason',
                  'released_at', 'refunded_at']
        read_only_fields = [f for f in fields if f not in ('title', 'amount', 'due_date', 'order')]


def project_detail(project, request):
    user = request.user
    data = ProjectSerializer(project, context={'request': request}).data
    is_client = user and user.id == project.client_id
    is_freelancer = user and user.id == project.freelancer_id
    data['is_mine'] = bool(is_client)
    if project.freelancer_id:
        data['freelancer'] = {**person(project.freelancer, request),
                              **freelancer_stats([project.freelancer_id])[project.freelancer_id]}
    if is_client or is_freelancer:
        data['milestones'] = MilestoneSerializer(project.milestones.all(), many=True).data
        if is_client or is_freelancer:
            phone_of = project.freelancer if is_client else project.client
            data['contact_phone'] = phone_of.phone if phone_of and project.status != Project.Status.OPEN else None
        totals = {s: 0 for s in ('escrow', 'released', 'refunded')}
        for m in project.milestones.all():
            if m.status in (Milestone.Status.FUNDED, Milestone.Status.SUBMITTED, Milestone.Status.DISPUTED):
                totals['escrow'] += m.amount
            elif m.status == Milestone.Status.RELEASED:
                totals['released'] += m.amount
            elif m.status == Milestone.Status.REFUNDED:
                totals['refunded'] += m.amount
        data['totals'] = totals
    if user and not is_client:
        mine = project.proposals.filter(freelancer=user).first()
        data['my_proposal'] = ProposalSerializer(mine).data if mine else None
    review = getattr(project, 'review', None)
    data['review'] = {'rating': review.rating, 'comment': review.comment} if review else None
    return data


class ProjectViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                     mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Freelance projects. List: open ones (q, category, budget_min).
    mine: projects I posted. working: projects I was hired for."""

    serializer_class = ProjectSerializer
    http_method_names = ['get', 'post', 'patch']

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = Project.objects.select_related('category', 'client__profile', 'freelancer__profile').prefetch_related(
            'skills')
        if self.action != 'list':
            return qs
        qs = qs.filter(status=Project.Status.OPEN, client__is_active=True)
        p = self.request.query_params
        if p.get('q'):
            qs = qs.filter(Q(title__icontains=p['q']) | Q(description__icontains=p['q'])
                           | Q(skills__name__icontains=p['q'])).distinct()
        if p.get('category'):
            qs = qs.filter(category_id=p['category'])
        if p.get('budget_min', '').isdigit():
            qs = qs.filter(budget_max__gte=int(p['budget_min']))
        return qs

    def retrieve(self, request, pk=None):
        project = self.get_object()
        user = request.user
        if project.status != Project.Status.OPEN and not (user and user.id in (project.client_id, project.freelancer_id)):
            return Response({'detail': 'المشروع مو موجود.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(project_detail(project, request))

    def perform_create(self, serializer):
        if Project.objects.filter(client=self.request.user, status=Project.Status.OPEN).count() >= 10:
            raise serializers.ValidationError({'detail': 'عندك 10 مشاريع مفتوحة.'})
        serializer.save()

    def _client_project(self, pk):
        project = get_object_or_404(self.get_queryset(), pk=pk)
        if project.client_id != self.request.user.id:
            raise PermissionDenied('هالمشروع مو إلك.')
        return project

    def partial_update(self, request, pk=None):
        project = self._client_project(pk)
        if project.status != Project.Status.OPEN:
            return Response({'detail': 'ما بتقدر تعدّل مشروع بلّش.'}, status=status.HTTP_400_BAD_REQUEST)
        return super().partial_update(request, pk=pk)

    def _list(self, qs):
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=False, methods=['get'])
    def mine(self, request):
        return self._list(self.get_queryset().filter(client=request.user))

    @action(detail=False, methods=['get'])
    def working(self, request):
        return self._list(self.get_queryset().filter(freelancer=request.user))

    @action(detail=True, methods=['post'])
    def propose(self, request, pk=None):
        project = get_object_or_404(self.get_queryset(), pk=pk)
        if project.status != Project.Status.OPEN:
            return Response({'detail': 'المشروع ما عاد يستقبل عروض.'}, status=status.HTTP_400_BAD_REQUEST)
        if project.client_id == request.user.id:
            return Response({'detail': 'ما بتقدر تقدّم عرض على مشروعك.'}, status=status.HTTP_400_BAD_REQUEST)
        if not Profile.objects.filter(user=request.user, is_freelancer=True).exists():
            return Response({'detail': 'فعّل "مستقل" بملفك الشخصي أول.', 'code': 'not_freelancer'},
                            status=status.HTTP_400_BAD_REQUEST)
        s = ProposalSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        old = project.proposals.filter(freelancer=request.user).first()
        if old and old.status not in (Proposal.Status.PENDING, Proposal.Status.WITHDRAWN):
            return Response({'detail': 'الرد على عرضك وصل.'}, status=status.HTTP_400_BAD_REQUEST)
        prop, created = Proposal.objects.update_or_create(
            project=project, freelancer=request.user, defaults={**s.validated_data, 'status': Proposal.Status.PENDING})
        if created:
            notify(project.client, 'new_proposal', f'عرض جديد على "{project.title}"',
                   f'{request.user.name}: {prop.amount:,} ل.س خلال {prop.days} يوم', ('project', project.id))
        return Response(ProposalSerializer(prop).data, status=status.HTTP_201_CREATED if created else 200)

    @action(detail=True, methods=['post'], url_path='withdraw-proposal')
    def withdraw_proposal(self, request, pk=None):
        prop = Proposal.objects.filter(project_id=pk, freelancer=request.user, status=Proposal.Status.PENDING).first()
        if prop is None:
            return Response({'detail': 'ما عندك عرض معلّق.'}, status=status.HTTP_400_BAD_REQUEST)
        prop.status = Proposal.Status.WITHDRAWN
        prop.save(update_fields=['status', 'updated_at'])
        return Response(ProposalSerializer(prop).data)

    @action(detail=True, methods=['get'])
    def proposals(self, request, pk=None):
        project = self._client_project(pk)
        props = list(project.proposals.exclude(status=Proposal.Status.WITHDRAWN).select_related('freelancer__profile'))
        stats = freelancer_stats([p.freelancer_id for p in props])
        return Response([{**ProposalSerializer(p).data, 'freelancer': {**person(p.freelancer, request),
                                                                         **stats[p.freelancer_id]}} for p in props])

    @action(detail=True, methods=['post'])
    def hire(self, request, pk=None):
        """{"proposal_id": N}: the project starts, with one milestone for the
        whole amount unless the client adds their own after."""
        project = self._client_project(pk)
        with transaction.atomic():
            project = Project.objects.select_for_update().get(pk=project.pk)
            if project.status != Project.Status.OPEN:
                return Response({'detail': 'وظّفت مستقل من قبل.'}, status=status.HTTP_400_BAD_REQUEST)
            prop = project.proposals.filter(pk=request.data.get('proposal_id') or 0,
                                            status=Proposal.Status.PENDING).select_related('freelancer').first()
            if prop is None:
                return Response({'proposal_id': ['العرض مو موجود أو انسحب.']}, status=status.HTTP_400_BAD_REQUEST)
            prop.status = Proposal.Status.ACCEPTED
            prop.save(update_fields=['status', 'updated_at'])
            others = list(project.proposals.filter(status=Proposal.Status.PENDING).select_related('freelancer'))
            project.proposals.filter(pk__in=[o.pk for o in others]).update(status=Proposal.Status.REJECTED)
            project.status, project.freelancer, project.accepted_proposal, project.hired_at = (
                Project.Status.IN_PROGRESS, prop.freelancer, prop, timezone.now())
            project.save()
            Milestone.objects.create(project=project, title='المشروع كامل', amount=prop.amount,
                                     due_date=timezone.localdate() + timezone.timedelta(days=prop.days))
        notify(prop.freelancer, 'proposal_accepted', f'انقبل عرضك على "{project.title}"',
               'استنى صاحب المشروع يحجز المبلغ قبل ما تبلّش.', ('project', project.id))
        for o in others:
            notify(o.freelancer, 'proposal_rejected', f'صاحب "{project.title}" اختار مستقل تاني', '',
                   ('project', project.id))
        return Response(project_detail(project, request))

    @action(detail=True, methods=['post'])
    def milestones(self, request, pk=None):
        """The client splits the work: add a milestone."""
        project = self._client_project(pk)
        if project.status != Project.Status.IN_PROGRESS:
            return Response({'detail': 'بتضيف مراحل لمشروع قيد التنفيذ بس.'}, status=status.HTTP_400_BAD_REQUEST)
        if project.milestones.count() >= 20:
            return Response({'detail': 'أكتر شي 20 مرحلة.'}, status=status.HTTP_400_BAD_REQUEST)
        s = MilestoneSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        s.save(project=project, order=project.milestones.count())
        return Response(project_detail(project, request), status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        project = self._client_project(pk)
        if project.status == Project.Status.OPEN:
            project.proposals.filter(status=Proposal.Status.PENDING).update(status=Proposal.Status.REJECTED)
        elif project.status == Project.Status.IN_PROGRESS:
            busy = project.milestones.filter(status__in=[Milestone.Status.FUNDED, Milestone.Status.SUBMITTED,
                                                         Milestone.Status.DISPUTED, Milestone.Status.AWAITING_PAYMENT])
            if busy.exists():
                return Response({'detail': 'في مراحل مبلغها محجوز أو عم تندفع. سكّرها أول.'},
                                status=status.HTTP_400_BAD_REQUEST)
            project.milestones.filter(status=Milestone.Status.PENDING).update(status=Milestone.Status.CANCELLED)
            notify(project.freelancer, 'project_cancelled', f'انلغى مشروع "{project.title}"', '',
                   ('project', project.id))
        else:
            return Response({'detail': 'المشروع مسكّر.'}, status=status.HTTP_400_BAD_REQUEST)
        project.status = Project.Status.CANCELLED
        project.save(update_fields=['status'])
        return Response(project_detail(project, request))

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        project = self._client_project(pk)
        ms = list(project.milestones.all())
        if project.status != Project.Status.IN_PROGRESS or any(m.status not in Milestone.CLOSED for m in ms) \
                or not any(m.status == Milestone.Status.RELEASED for m in ms):
            return Response({'detail': 'بتسكّر المشروع لما تخلص كل المراحل وتندفع وحدة عالأقل.'},
                            status=status.HTTP_400_BAD_REQUEST)
        project.status, project.completed_at = Project.Status.COMPLETED, timezone.now()
        project.save(update_fields=['status', 'completed_at'])
        notify(project.freelancer, 'project_completed', f'خلص مشروع "{project.title}"', 'يعطيك العافية!',
               ('project', project.id))
        return Response(project_detail(project, request))

    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):
        project = self._client_project(pk)
        if project.status != Project.Status.COMPLETED or FreelanceReview.objects.filter(project=project).exists():
            return Response({'detail': 'بتقيّم مرة وحدة بعد ما يخلص المشروع.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            rating = int(request.data.get('rating'))
        except (TypeError, ValueError):
            rating = 0
        if not 1 <= rating <= 5:
            return Response({'rating': ['التقييم من 1 لـ 5.']}, status=status.HTTP_400_BAD_REQUEST)
        FreelanceReview.objects.create(project=project, freelancer=project.freelancer, rating=rating,
                                       comment=str(request.data.get('comment', ''))[:600])
        notify(project.freelancer, 'new_review', f'تقييم جديد: {"★" * rating}', project.title, ('project', project.id))
        project.refresh_from_db()
        return Response(project_detail(project, request), status=status.HTTP_201_CREATED)


class MilestoneActionView(APIView):
    """POST /api/milestones/{id}/{action}.
    Client: fund, refresh, approve, revise {note}, refund {reason}, dispute {reason}, cancel.
    Freelancer: submit {note, link}, dispute {reason}."""

    CLIENT = {'fund', 'refresh', 'approve', 'revise', 'refund', 'cancel'}
    FREELANCER = {'submit'}
    BOTH = {'dispute'}

    def post(self, request, pk, what):
        m = get_object_or_404(Milestone.objects.select_related('project__client', 'project__freelancer'), pk=pk)
        uid = request.user.id
        role = 'client' if uid == m.project.client_id else 'freelancer' if uid == m.project.freelancer_id else None
        if role is None:
            raise PermissionDenied('هالمشروع مو إلك.')
        if what not in self.CLIENT | self.FREELANCER | self.BOTH:
            return Response(status=status.HTTP_404_NOT_FOUND)
        if (what in self.CLIENT and role != 'client') or (what in self.FREELANCER and role != 'freelancer'):
            raise PermissionDenied('هالخطوة مو إلك.')
        note = str(request.data.get('note') or request.data.get('reason') or '').strip()
        try:
            if what == 'fund':
                m = escrow.fund(m)
            elif what == 'refresh':
                m = escrow.refresh(m)
            elif what == 'submit':
                link = str(request.data.get('link', '')).strip()
                if link and not link.startswith(('http://', 'https://')):
                    return Response({'link': ['الرابط لازم يبلّش بـ https://']}, status=status.HTTP_400_BAD_REQUEST)
                if not note and not link:
                    return Response({'note': ['اكتب شو سلّمت أو حط رابط.']}, status=status.HTTP_400_BAD_REQUEST)
                m = escrow.submit(m, note, link[:200])
            elif what == 'approve':
                m = escrow.release(m)
            elif what == 'revise':
                if not note:
                    return Response({'note': ['اكتب شو بدك يتعدّل.']}, status=status.HTTP_400_BAD_REQUEST)
                m = escrow.ask_revision(m, note)
            elif what == 'refund':
                m = escrow.refund(m, note)
            elif what == 'cancel':
                m = escrow.cancel(m)
            elif what == 'dispute':
                if not note:
                    return Response({'reason': ['اكتب سبب الخلاف.']}, status=status.HTTP_400_BAD_REQUEST)
                m = escrow.dispute(m, note)
                other = m.project.freelancer if role == 'client' else m.project.client
                notify(other, 'milestone_disputed', f'خلاف على "{m.title}"', 'فريق ترياق رح يراجع ويقرر.',
                       ('project', m.project_id))
        except escrow.EscrowError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        m.refresh_from_db()
        return Response(MilestoneSerializer(m).data)


class BankWebhookView(APIView):
    """Teryaq Bank tells us a payment succeeded, expired or was cancelled."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        body = request.body
        if not bank.verify_signature(request.headers.get('Teryaq-Signature'), body,
                                     settings.TERYAQ_BANK_WEBHOOK_SECRET):
            return Response({'error': 'bad signature'}, status=400)
        try:
            event = json.loads(body)
        except ValueError:
            return Response({'error': 'bad body'}, status=400)
        data = event.get('data') or {}
        kind = {'payment.succeeded': 'succeeded', 'payment.expired': 'expired',
                'payment.cancelled': 'cancelled'}.get(event.get('type'))
        if kind and data.get('id'):
            escrow.apply_bank_status(data['id'], kind, data.get('amount_minor'))
        return Response({'received': True})


class MyPayoutsView(APIView):
    """What Teryaq owes me (or paid me) for released milestones."""

    def get(self, request):
        rows = Payout.objects.filter(freelancer=request.user).select_related('milestone__project')
        owed = sum(p.net for p in rows if p.status == Payout.Status.OWED)
        return Response({'owed': owed, 'items': [{
            'id': p.id, 'project': p.milestone.project.title, 'milestone': p.milestone.title, 'gross': p.gross,
            'fee': p.fee, 'net': p.net, 'status': p.status, 'status_label': p.get_status_display(),
            'reference': p.reference, 'paid_at': p.paid_at, 'created_at': p.created_at,
        } for p in rows[:100]]})


class FreelancerReviewsView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, user_id):
        rows = FreelanceReview.objects.filter(freelancer_id=user_id).select_related('project')[:50]
        return Response({**freelancer_stats([user_id])[user_id], 'items': [
            {'rating': r.rating, 'comment': r.comment, 'project': r.project.title, 'created_at': r.created_at}
            for r in rows]})
