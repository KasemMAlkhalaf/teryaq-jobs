import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from .phone import normalize_phone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, password=None, **extra):
        user = self.model(phone=normalize_phone(phone), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        return self.create_user(phone, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """One account per person, signed in with a phone number and password.
    The same account can look for work, offer a trade, freelance and run
    companies; what it does lives in its profile and memberships."""

    phone = models.CharField('الهاتف', max_length=20, unique=True)
    name = models.CharField('الاسم', max_length=120)
    is_active = models.BooleanField('فعّال', default=True)
    is_staff = models.BooleanField('فريق ترياق', default=False)
    date_joined = models.DateTimeField('تاريخ التسجيل', default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = 'phone'
    REQUIRED_FIELDS = ['name']

    class Meta:
        verbose_name = 'مستخدم'
        verbose_name_plural = 'المستخدمون'

    def __str__(self):
        return f'{self.name} ({self.phone})'


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


class ApiToken(models.Model):
    """A bearer token from phone + password. Only a hash of the secret is
    stored, so a database leak does not leak sessions."""

    key_hash = models.CharField(max_length=64, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tokens')
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = 'جلسة دخول'
        verbose_name_plural = 'جلسات الدخول'

    @classmethod
    def issue(cls, user, days=60):
        secret = secrets.token_urlsafe(32)
        token = cls.objects.create(
            key_hash=hash_secret(secret), user=user, expires_at=timezone.now() + timedelta(days=days)
        )
        return token, secret

    @classmethod
    def find(cls, secret: str):
        return (
            cls.objects.select_related('user')
            .filter(key_hash=hash_secret(secret), expires_at__gt=timezone.now())
            .first()
        )
