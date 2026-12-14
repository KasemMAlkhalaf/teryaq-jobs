from django.urls import path

from . import views

app_name = 'dash'

urlpatterns = [
    path('', views.home, name='home'),
    path('login', views.login_view, name='login'),
    path('logout', views.logout_view, name='logout'),
    path('companies/new', views.company_new, name='company_new'),
    path('c/<int:cid>', views.company, name='company'),
    path('c/<int:cid>/edit', views.company_edit, name='company_edit'),
    path('c/<int:cid>/team', views.team, name='team'),
    path('c/<int:cid>/team/<int:member_id>/remove', views.team_remove, name='team_remove'),
    path('c/<int:cid>/jobs/new', views.job_form, name='job_new'),
    path('c/<int:cid>/jobs/<int:jid>/edit', views.job_form, name='job_edit'),
    path('c/<int:cid>/jobs/<int:jid>/<str:what>', views.job_action, name='job_action'),
    path('c/<int:cid>/jobs/<int:jid>', views.applicants, name='applicants'),
    path('c/<int:cid>/applications/<int:aid>', views.application, name='application'),
    path('staff', views.staff_home, name='staff'),
    path('staff/companies', views.staff_companies, name='staff_companies'),
    path('staff/skills', views.staff_skills, name='staff_skills'),
    path('staff/disputes', views.staff_disputes, name='staff_disputes'),
    path('staff/payouts', views.staff_payouts, name='staff_payouts'),
]
