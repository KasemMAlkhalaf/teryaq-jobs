from django.contrib.auth import authenticate, get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import ApiToken
from .phone import normalize_phone

User = get_user_model()


def user_json(user):
    return {'id': user.id, 'name': user.name, 'phone': user.phone, 'is_staff': user.is_staff}


def session_json(user, token, secret):
    from apps.profiles.models import Profile

    Profile.objects.get_or_create(user=user)
    return {'token': secret, 'expires_at': token.expires_at, 'user': user_json(user)}


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        try:
            return normalize_phone(super().to_internal_value(data))
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages)


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    phone = PhoneField()
    password = serializers.CharField(style={'input_type': 'password'})

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError('اكتب اسمك.')
        return value

    def validate_phone(self, value):
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError('هذا الرقم مسجّل من قبل، سجّل الدخول.')
        return value

    def validate(self, attrs):
        try:
            password_validation.validate_password(attrs['password'], User(name=attrs['name'], phone=attrs['phone']))
        except DjangoValidationError as e:
            raise serializers.ValidationError({'password': list(e.messages)})
        return attrs


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'register'

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        with transaction.atomic():
            user = User.objects.create_user(**s.validated_data)
            token, secret = ApiToken.issue(user)
        return Response(session_json(user, token, secret), status=status.HTTP_201_CREATED)


class LoginSerializer(serializers.Serializer):
    phone = serializers.CharField()
    password = serializers.CharField(style={'input_type': 'password'})


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            phone = normalize_phone(s.validated_data['phone'])
        except DjangoValidationError:
            phone = None
        user = phone and authenticate(request, phone=phone, password=s.validated_data['password'])
        if not user:
            return Response({'detail': 'رقم الهاتف أو كلمة السر غير صحيحة.'}, status=status.HTTP_400_BAD_REQUEST)
        token, secret = ApiToken.issue(user)
        return Response(session_json(user, token, secret))


class LogoutView(APIView):
    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField()
    new_password = serializers.CharField()

    def validate(self, attrs):
        user = self.context['user']
        if not user.check_password(attrs['old_password']):
            raise serializers.ValidationError({'old_password': ['كلمة السر الحالية غير صحيحة.']})
        try:
            password_validation.validate_password(attrs['new_password'], user)
        except DjangoValidationError as e:
            raise serializers.ValidationError({'new_password': list(e.messages)})
        return attrs


class MeView(APIView):
    """GET the signed-in account; PATCH its name."""

    def get(self, request):
        return Response(user_json(request.user))

    def patch(self, request):
        name = str(request.data.get('name', '')).strip()
        if len(name) < 2:
            return Response({'name': ['اكتب اسمك.']}, status=status.HTTP_400_BAD_REQUEST)
        request.user.name = name[:120]
        request.user.save(update_fields=['name'])
        return Response(user_json(request.user))


class ChangePasswordView(APIView):
    """Change the password and sign out every other session."""

    def post(self, request):
        s = ChangePasswordSerializer(data=request.data, context={'user': request.user})
        s.is_valid(raise_exception=True)
        request.user.set_password(s.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        request.user.tokens.exclude(pk=request.auth.pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
