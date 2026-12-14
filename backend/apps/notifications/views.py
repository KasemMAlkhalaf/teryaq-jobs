from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'kind', 'title', 'body', 'target_type', 'target_id', 'is_read', 'created_at']


class NotificationListView(generics.ListAPIView):
    """My notices, newest first; ?unread=1 for unread only."""

    serializer_class = NotificationSerializer

    def get_queryset(self):
        qs = self.request.user.notifications.all()
        if self.request.query_params.get('unread') == '1':
            qs = qs.filter(is_read=False)
        return qs


class UnreadCountView(APIView):
    """Cheap call for the app's badge, polled every minute or so."""

    def get(self, request):
        return Response({'unread': request.user.notifications.filter(is_read=False).count()})


class MarkReadView(APIView):
    """POST {"ids": [..]} to mark some, or {} to mark all."""

    def post(self, request):
        qs = request.user.notifications.filter(is_read=False)
        ids = request.data.get('ids')
        if ids is not None:
            if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
                return Response({'ids': ['قائمة أرقام.']}, status=status.HTTP_400_BAD_REQUEST)
            qs = qs.filter(id__in=ids)
        return Response({'marked': qs.update(is_read=True)})
