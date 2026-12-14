from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve
from rest_framework.routers import SimpleRouter

from apps.accounts import views as accounts
from apps.catalog import views as catalog
from apps.freelance import views as freelance
from apps.jobs import views as jobs
from apps.notifications import views as notifications
from apps.profiles import views as profiles
from apps.trades import views as trades

admin.site.site_header = 'إدارة ترياق جوب'
admin.site.site_title = 'ترياق جوب'
admin.site.index_title = 'لوحة التحكم'

router = SimpleRouter(trailing_slash=False)
router.register('profile/experiences', profiles.ExperienceViewSet, basename='experience')
router.register('profile/educations', profiles.EducationViewSet, basename='education')
router.register('companies', profiles.CompanyViewSet, basename='company')
router.register('jobs', jobs.JobViewSet, basename='job')
router.register('applications', jobs.ApplicationViewSet, basename='application')
router.register('requests', trades.ServiceRequestViewSet, basename='request')
router.register('projects', freelance.ProjectViewSet, basename='project')


def health(request):
    return JsonResponse({'ok': True, 'service': 'teryaq-jobs'})


api = [
    path('health', health),
    path('auth/register', accounts.RegisterView.as_view()),
    path('auth/login', accounts.LoginView.as_view()),
    path('auth/logout', accounts.LogoutView.as_view()),
    path('auth/me', accounts.MeView.as_view()),
    path('auth/password', accounts.ChangePasswordView.as_view()),
    path('locations', catalog.LocationsView.as_view()),
    path('categories', catalog.CategoriesView.as_view()),
    path('skills', catalog.SkillsView.as_view()),
    path('profile', profiles.MyProfileView.as_view()),
    path('profiles/<int:user_id>', profiles.PublicProfileView.as_view()),
    path('companies/<int:pk>/members', profiles.MembersView.as_view()),
    path('companies/<int:pk>/members/<int:member_id>', profiles.MemberDetailView.as_view()),
    path('pros', trades.NearbyProsView.as_view()),
    path('pros/<int:user_id>/reviews', trades.ProReviewsView.as_view()),
    path('milestones/<int:pk>/<str:what>', freelance.MilestoneActionView.as_view()),
    path('payouts/mine', freelance.MyPayoutsView.as_view()),
    path('freelancers/<int:user_id>/reviews', freelance.FreelancerReviewsView.as_view()),
    path('bank/webhook', freelance.BankWebhookView.as_view()),
    path('notifications', notifications.NotificationListView.as_view()),
    path('notifications/unread', notifications.UnreadCountView.as_view()),
    path('notifications/read', notifications.MarkReadView.as_view()),
    path('', include(router.urls)),
]

urlpatterns = [
    path('admin/', admin.site.urls),
    path('dash/', include('apps.dashboard.urls')),
    path('api/', include(api)),
]

if settings.SERVE_MEDIA:
    urlpatterns += [re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT})]
