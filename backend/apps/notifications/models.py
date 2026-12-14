from django.conf import settings
from django.db import models


class Notification(models.Model):
    """An in-app notice. `target` tells the app which screen to open, e.g.
    ("application", 12) or ("request", 5)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    kind = models.CharField('النوع', max_length=40)
    title = models.CharField('العنوان', max_length=140)
    body = models.CharField('النص', max_length=400, blank=True)
    target_type = models.CharField(max_length=20, blank=True)
    target_id = models.PositiveBigIntegerField(null=True, blank=True)
    is_read = models.BooleanField('مقروء', default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['user', 'is_read', '-created_at'])]
        verbose_name = 'إشعار'
        verbose_name_plural = 'الإشعارات'

    def __str__(self):
        return self.title


def notify(user, kind, title, body='', target=None):
    """Send a notice unless the user is the one who caused it (pass that as None)."""
    if user is None:
        return None
    target_type, target_id = target if target else ('', None)
    return Notification.objects.create(
        user=user, kind=kind, title=title[:140], body=body[:400], target_type=target_type, target_id=target_id
    )
