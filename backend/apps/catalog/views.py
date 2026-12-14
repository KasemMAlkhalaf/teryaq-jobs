from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Governorate, Skill


class LocationsView(APIView):
    """Every governorate with its cities, for pickers. Small and rarely
    changes, so it comes in one response."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        govs = Governorate.objects.prefetch_related('cities')
        return Response([
            {
                'id': g.id, 'slug': g.slug, 'name': g.name, 'lat': g.lat, 'lng': g.lng,
                'cities': [{'id': c.id, 'name': c.name} for c in g.cities.all()],
            }
            for g in govs
        ])


class CategoriesView(APIView):
    """Active categories; ?kind=job|trade|freelance to get one section."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        qs = Category.objects.filter(is_active=True)
        kind = request.query_params.get('kind')
        if kind:
            qs = qs.filter(kind=kind)
        return Response([
            {'id': c.id, 'slug': c.slug, 'kind': c.kind, 'name': c.name, 'icon': c.icon} for c in qs
        ])


class SkillsView(APIView):
    """Approved skills for autocomplete: ?q=pyt (at most 20)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        qs = Skill.objects.filter(is_approved=True)
        q = request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(name__icontains=q)
        return Response([{'id': s.id, 'name': s.name} for s in qs[:20]])
