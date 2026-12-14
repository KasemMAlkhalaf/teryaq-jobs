from django.utils import timezone
from rest_framework import authentication, exceptions


class ApiTokenAuthentication(authentication.BaseAuthentication):
    keyword = 'Bearer'

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).decode('latin-1').split()
        if not header or header[0] != self.keyword:
            return None
        if len(header) != 2:
            raise exceptions.AuthenticationFailed('رمز الدخول غير صالح.')
        from .models import ApiToken

        token = ApiToken.find(header[1])
        if token is None:
            raise exceptions.AuthenticationFailed('انتهت الجلسة، سجّل الدخول من جديد.')
        if not token.user.is_active:
            raise exceptions.AuthenticationFailed('هذا الحساب موقوف.')
        now = timezone.now()
        if token.last_used_at is None or (now - token.last_used_at).total_seconds() > 300:
            type(token).objects.filter(pk=token.pk).update(last_used_at=now)
        return token.user, token

    def authenticate_header(self, request):
        return self.keyword
