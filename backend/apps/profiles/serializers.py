import re
from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.accounts.phone import _DIGITS as ARABIC_DIGITS, normalize_phone
from apps.catalog.models import Category, City, Skill

from .models import Company, CompanyMember, Education, Experience, Profile


def city_json(city):
    if city is None:
        return None
    return {'id': city.id, 'name': city.name, 'governorate': city.governorate.name}


def category_json(c):
    return {'id': c.id, 'slug': c.slug, 'kind': c.kind, 'name': c.name, 'icon': c.icon}


class SkillNamesField(serializers.ListField):
    """Skills as a list of names: written as names, read from the M2M."""

    def to_representation(self, value):
        return [s.name for s in value.all()]


def image_url(request, f):
    if not f:
        return None
    return request.build_absolute_uri(f.url) if request else f.url


class ExperienceSerializer(serializers.ModelSerializer):
    city_id = serializers.PrimaryKeyRelatedField(
        source='city', queryset=City.objects.all(), allow_null=True, required=False
    )
    city = serializers.SerializerMethodField()

    class Meta:
        model = Experience
        fields = ['id', 'title', 'company_name', 'city_id', 'city', 'start_date', 'end_date', 'description']

    def get_city(self, obj):
        return city_json(obj.city)

    def validate(self, attrs):
        start = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        end = attrs.get('end_date', getattr(self.instance, 'end_date', None))
        if start and start > date.today():
            raise serializers.ValidationError({'start_date': ['تاريخ البداية لازم يكون بالماضي.']})
        if start and end and end < start:
            raise serializers.ValidationError({'end_date': ['تاريخ النهاية قبل تاريخ البداية.']})
        return attrs


class EducationSerializer(serializers.ModelSerializer):
    degree_label = serializers.CharField(source='get_degree_display', read_only=True)

    class Meta:
        model = Education
        fields = ['id', 'school', 'degree', 'degree_label', 'field', 'start_year', 'end_year']

    def validate(self, attrs):
        start = attrs.get('start_year', getattr(self.instance, 'start_year', None))
        end = attrs.get('end_year', getattr(self.instance, 'end_year', None))
        if start and end and end < start:
            raise serializers.ValidationError({'end_year': ['سنة التخرج قبل سنة البداية.']})
        return attrs


class ProfileSerializer(serializers.ModelSerializer):
    """The signed-in person's own profile, everything editable."""

    id = serializers.IntegerField(source='user_id', read_only=True)
    name = serializers.CharField(source='user.name', read_only=True)
    phone = serializers.CharField(source='user.phone', read_only=True)
    photo = serializers.ImageField(required=False, allow_null=True)
    city_id = serializers.PrimaryKeyRelatedField(
        source='city', queryset=City.objects.select_related('governorate'), allow_null=True, required=False
    )
    city = serializers.SerializerMethodField()
    skills = SkillNamesField(child=serializers.CharField(max_length=60), required=False, max_length=40)
    category_ids = serializers.PrimaryKeyRelatedField(
        source='categories', many=True, queryset=Category.objects.filter(is_active=True), required=False
    )
    categories = serializers.SerializerMethodField()
    experiences = ExperienceSerializer(many=True, read_only=True)
    educations = EducationSerializer(many=True, read_only=True)
    completeness = serializers.IntegerField(read_only=True)

    class Meta:
        model = Profile
        fields = [
            'id', 'name', 'phone', 'photo', 'headline', 'bio', 'city_id', 'city', 'skills',
            'category_ids', 'categories', 'show_phone',
            'open_to_work',
            'is_tradesperson', 'lat', 'lng', 'service_radius_km',
            'is_freelancer', 'hourly_rate', 'rate_currency',
            'experiences', 'educations', 'completeness', 'updated_at',
        ]
        read_only_fields = ['updated_at']

    def get_city(self, obj):
        return city_json(obj.city)

    def get_categories(self, obj):
        return [category_json(c) for c in obj.categories.all()]

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data['photo'] = image_url(self.context.get('request'), obj.photo)
        return data

    def validate(self, attrs):
        def value(name):
            return attrs.get(name, getattr(self.instance, name, None))

        lat, lng = value('lat'), value('lng')
        if (lat is None) != (lng is None):
            raise serializers.ValidationError({'lat': ['حدّد الموقع كامل (خط العرض والطول).']})
        if lat is not None and not (32.0 <= lat <= 37.5 and 35.5 <= lng <= 42.5):
            raise serializers.ValidationError({'lat': ['الموقع لازم يكون جوّا سوريا.']})
        if value('is_tradesperson') and lat is None:
            raise serializers.ValidationError({'lat': ['الحرفي لازم يحدّد موقعو لحتى يلاقيه الناس القريبين.']})
        cats = attrs.get('categories')
        if cats is None and self.instance is not None:
            cats = list(self.instance.categories.all())
        cats = cats or []
        if value('is_tradesperson') and not any(c.kind == Category.TRADE for c in cats):
            raise serializers.ValidationError({'category_ids': ['اختار حرفة وحدة عالأقل.']})
        if value('is_freelancer') and not any(c.kind == Category.FREELANCE for c in cats):
            raise serializers.ValidationError({'category_ids': ['اختار مجال فريلانس واحد عالأقل.']})
        return attrs

    @transaction.atomic
    def update(self, instance, validated_data):
        skills = validated_data.pop('skills', None)
        categories = validated_data.pop('categories', None)
        if 'photo' in validated_data and validated_data['photo'] is None:
            instance.photo.delete(save=False)
            validated_data['photo'] = ''
        instance = super().update(instance, validated_data)
        if skills is not None:
            objs = {s.id: s for s in (Skill.from_name(n) for n in skills) if s}
            instance.skills.set(objs.values())
        if categories is not None:
            instance.categories.set(categories)
        return instance


class PublicProfileSerializer(ProfileSerializer):
    """What other people see. The phone only if the person allowed it, and
    the trade location rounded to about a kilometre."""

    class Meta(ProfileSerializer.Meta):
        read_only_fields = ProfileSerializer.Meta.fields

    def to_representation(self, obj):
        data = super().to_representation(obj)
        for private in ('show_phone', 'completeness', 'updated_at'):
            data.pop(private, None)
        if not obj.show_phone:
            data['phone'] = None
        if not obj.is_tradesperson:
            data['lat'] = data['lng'] = None
            data.pop('service_radius_km', None)
        elif obj.lat is not None:
            data['lat'], data['lng'] = round(obj.lat, 2), round(obj.lng, 2)
        if not obj.is_freelancer:
            data['hourly_rate'] = None
        return data


class CompanySerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(required=False, allow_null=True)
    category_id = serializers.PrimaryKeyRelatedField(
        source='category', queryset=Category.objects.filter(kind=Category.JOB, is_active=True),
        allow_null=True, required=False,
    )
    category = serializers.SerializerMethodField()
    city_id = serializers.PrimaryKeyRelatedField(
        source='city', queryset=City.objects.select_related('governorate'), allow_null=True, required=False
    )
    city = serializers.SerializerMethodField()
    size_label = serializers.CharField(source='get_size_display', read_only=True)
    my_role = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            'id', 'name', 'logo', 'about', 'category_id', 'category', 'city_id', 'city', 'address',
            'website', 'phone', 'size', 'size_label', 'is_verified', 'created_at', 'my_role',
        ]
        read_only_fields = ['is_verified', 'created_at']

    def get_category(self, obj):
        return category_json(obj.category) if obj.category else None

    def get_city(self, obj):
        return city_json(obj.city)

    def get_my_role(self, obj):
        request = self.context.get('request')
        m = obj.member(request.user) if request else None
        return m.role if m else None

    def to_representation(self, obj):
        data = super().to_representation(obj)
        data['logo'] = image_url(self.context.get('request'), obj.logo)
        return data

    def validate_name(self, value):
        value = ' '.join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError('اكتب اسم الشركة.')
        return value

    def validate_phone(self, value):
        if not value:
            return value
        try:
            return normalize_phone(value)
        except DjangoValidationError:
            pass
        # A landline such as 011 222 3344: keep the digits.
        digits = re.sub(r'[\s\-()]', '', str(value).translate(ARABIC_DIGITS))
        if not re.fullmatch(r'\+?\d{7,15}', digits):
            raise serializers.ValidationError('رقم الهاتف غير صحيح.')
        return digits

    @transaction.atomic
    def create(self, validated_data):
        user = self.context['request'].user
        company = Company.objects.create(created_by=user, **validated_data)
        CompanyMember.objects.create(company=company, user=user, role=CompanyMember.Role.OWNER)
        return company

    def update(self, instance, validated_data):
        if 'logo' in validated_data and validated_data['logo'] is None:
            instance.logo.delete(save=False)
            validated_data['logo'] = ''
        return super().update(instance, validated_data)


class MemberSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='user.name', read_only=True)
    phone = serializers.CharField(source='user.phone', read_only=True)
    role_label = serializers.CharField(source='get_role_display', read_only=True)

    class Meta:
        model = CompanyMember
        fields = ['id', 'user_id', 'name', 'phone', 'role', 'role_label', 'added_at']
        read_only_fields = ['user_id', 'added_at']
