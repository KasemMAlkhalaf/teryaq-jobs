from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import User


class JobsUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ('phone', 'name')


class JobsUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = '__all__'


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = JobsUserChangeForm
    add_form = JobsUserCreationForm
    ordering = ('-date_joined',)
    list_display = ('name', 'phone', 'is_active', 'is_staff', 'date_joined')
    list_filter = ('is_active', 'is_staff')
    search_fields = ('name', 'phone')
    fieldsets = (
        (None, {'fields': ('phone', 'name', 'password')}),
        ('الصلاحيات', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('التواريخ', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = ((None, {'classes': ('wide',), 'fields': ('phone', 'name', 'password1', 'password2')}),)
