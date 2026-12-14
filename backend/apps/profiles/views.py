from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.phone import normalize_phone

from .models import Company, CompanyMember, Profile
from .serializers import (
    CompanySerializer, EducationSerializer, ExperienceSerializer, MemberSerializer, ProfileSerializer,
    PublicProfileSerializer,
)

User = get_user_model()
PARSERS = [JSONParser, MultiPartParser, FormParser]


def profile_queryset():
    return Profile.objects.select_related('user', 'city__governorate').prefetch_related(
        'skills', 'categories', 'experiences__city__governorate', 'educations'
    )


class MyProfileView(APIView):
    """GET or PATCH the signed-in person's profile (JSON, or multipart for the photo)."""

    parser_classes = PARSERS

    def get_object(self, request):
        Profile.objects.get_or_create(user=request.user)
        return profile_queryset().get(user=request.user)

    def get(self, request):
        return Response(ProfileSerializer(self.get_object(request), context={'request': request}).data)

    def patch(self, request):
        s = ProfileSerializer(self.get_object(request), data=request.data, partial=True, context={'request': request})
        s.is_valid(raise_exception=True)
        s.save()
        return Response(ProfileSerializer(self.get_object(request), context={'request': request}).data)


class PublicProfileView(generics.RetrieveAPIView):
    """Someone else's profile, by user id."""

    permission_classes = [permissions.AllowAny]
    serializer_class = PublicProfileSerializer
    lookup_field = 'user_id'

    def get_queryset(self):
        return profile_queryset().filter(user__is_active=True)


class OwnProfileItemViewSet(viewsets.ModelViewSet):
    """Experience or education rows of the signed-in person."""

    http_method_names = ['get', 'post', 'patch', 'delete']
    pagination_class = None
    related_name = None

    def profile(self):
        return Profile.objects.get_or_create(user=self.request.user)[0]

    def get_queryset(self):
        return getattr(self.profile(), self.related_name).all()

    def perform_create(self, serializer):
        if getattr(self.profile(), self.related_name).count() >= 30:
            raise serializers.ValidationError({'detail': 'وصلت للحد الأقصى (30).'})
        serializer.save(profile=self.profile())


class ExperienceViewSet(OwnProfileItemViewSet):
    serializer_class = ExperienceSerializer
    related_name = 'experiences'


class EducationViewSet(OwnProfileItemViewSet):
    serializer_class = EducationSerializer
    related_name = 'educations'


class IsCompanyOwner(permissions.BasePermission):
    message = 'هاد الشي لمالك الشركة بس.'

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        m = obj.member(request.user)
        return m is not None and m.role == CompanyMember.Role.OWNER


class CompanyViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                     mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Companies. Anyone can browse (?q=, ?city=, ?governorate=, ?category=,
    ?verified=1); a signed-in user can create one and becomes its owner;
    only owners edit it and manage its members."""

    serializer_class = CompanySerializer
    parser_classes = PARSERS
    http_method_names = ['get', 'post', 'patch']

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated(), IsCompanyOwner()]

    def get_queryset(self):
        qs = Company.objects.filter(is_active=True).select_related('category', 'city__governorate')
        if self.action != 'list':
            return qs
        p = self.request.query_params
        if p.get('q'):
            qs = qs.filter(Q(name__icontains=p['q']) | Q(about__icontains=p['q']))
        if p.get('city'):
            qs = qs.filter(city_id=p['city'])
        if p.get('governorate'):
            qs = qs.filter(city__governorate_id=p['governorate'])
        if p.get('category'):
            qs = qs.filter(category_id=p['category'])
        if p.get('verified') == '1':
            qs = qs.filter(is_verified=True)
        return qs

    def perform_create(self, serializer):
        if CompanyMember.objects.filter(user=self.request.user, role=CompanyMember.Role.OWNER).count() >= 10:
            raise serializers.ValidationError({'detail': 'ما بتقدر تملك أكتر من 10 شركات.'})
        serializer.save()

    @action(detail=False, methods=['get'], pagination_class=None)
    def mine(self, request):
        """Companies the signed-in user belongs to, with their role."""
        qs = Company.objects.filter(is_active=True, members__user=request.user).select_related(
            'category', 'city__governorate'
        )
        return Response(CompanySerializer(qs, many=True, context={'request': request}).data)


class MembersView(APIView):
    """GET the team of a company (members only); POST {phone, role} to add a
    registered user (owners only)."""

    def company(self, request, pk, owner=False):
        company = get_object_or_404(Company, pk=pk, is_active=True)
        m = company.member(request.user)
        if m is None or (owner and m.role != CompanyMember.Role.OWNER):
            raise PermissionDenied('هاد الشي لمالك الشركة بس.' if owner else 'إنت مو من فريق هالشركة.')
        return company

    def get(self, request, pk):
        company = self.company(request, pk)
        return Response(MemberSerializer(company.members.select_related('user'), many=True).data)

    def post(self, request, pk):
        company = self.company(request, pk, owner=True)
        role = request.data.get('role', CompanyMember.Role.RECRUITER)
        if role not in CompanyMember.Role.values:
            return Response({'role': ['دور غير معروف.']}, status=status.HTTP_400_BAD_REQUEST)
        try:
            phone = normalize_phone(request.data.get('phone'))
        except DjangoValidationError as e:
            return Response({'phone': e.messages}, status=status.HTTP_400_BAD_REQUEST)
        user = User.objects.filter(phone=phone, is_active=True).first()
        if user is None:
            return Response({'phone': ['ما في حساب بترياق جوب بهالرقم. خلّيه يسجّل أول.']},
                            status=status.HTTP_400_BAD_REQUEST)
        if company.members.filter(user=user).exists():
            return Response({'phone': ['هالشخص موجود بالفريق من قبل.']}, status=status.HTTP_400_BAD_REQUEST)
        m = CompanyMember.objects.create(company=company, user=user, role=role)
        return Response(MemberSerializer(m).data, status=status.HTTP_201_CREATED)


class MemberDetailView(MembersView):
    """PATCH {role} or DELETE a member (owners only). A company always keeps
    at least one owner; a member can also remove themselves."""

    http_method_names = ['get', 'patch', 'delete', 'options']

    def target(self, company, member_id):
        return get_object_or_404(company.members.select_related('user'), pk=member_id)

    def _would_lose_last_owner(self, company, member):
        return member.role == CompanyMember.Role.OWNER and company.members.filter(
            role=CompanyMember.Role.OWNER).count() == 1

    @transaction.atomic
    def patch(self, request, pk, member_id):
        company = self.company(request, pk, owner=True)
        member = self.target(company, member_id)
        role = request.data.get('role')
        if role not in CompanyMember.Role.values:
            return Response({'role': ['دور غير معروف.']}, status=status.HTTP_400_BAD_REQUEST)
        if role != member.role and self._would_lose_last_owner(company, member):
            return Response({'detail': 'لازم يضل للشركة مالك واحد عالأقل.'}, status=status.HTTP_400_BAD_REQUEST)
        member.role = role
        member.save(update_fields=['role'])
        return Response(MemberSerializer(member).data)

    @transaction.atomic
    def delete(self, request, pk, member_id):
        company = get_object_or_404(Company, pk=pk, is_active=True)
        member = self.target(company, member_id)
        if member.user_id != request.user.id:
            self.company(request, pk, owner=True)
        if self._would_lose_last_owner(company, member):
            return Response({'detail': 'لازم يضل للشركة مالك واحد عالأقل.'}, status=status.HTTP_400_BAD_REQUEST)
        member.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get(self, request, pk, member_id):
        company = self.company(request, pk)
        return Response(MemberSerializer(self.target(company, member_id)).data)
