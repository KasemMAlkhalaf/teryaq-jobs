import re

from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.phone import _DIGITS as ARABIC_DIGITS, normalize_phone
from apps.catalog.models import Category, City, Skill
from apps.jobs.models import Application, Job
from apps.profiles.models import Company, CompanyMember


class LoginForm(forms.Form):
    phone = forms.CharField(label='رقم الموبايل', max_length=20,
                            widget=forms.TextInput(attrs={'placeholder': '09XXXXXXXX', 'autofocus': True,
                                                          'inputmode': 'tel', 'dir': 'ltr'}))
    password = forms.CharField(label='كلمة السر', widget=forms.PasswordInput)

    def clean_phone(self):
        try:
            return normalize_phone(self.cleaned_data['phone'])
        except ValidationError:
            raise ValidationError('رقم الموبايل غير صحيح.')


class CityChoice(forms.ModelChoiceField):
    def label_from_instance(self, c):
        return f'{c.governorate.name} — {c.name}' if c.name != c.governorate.name else c.name


def city_field():
    return CityChoice(queryset=City.objects.select_related('governorate').order_by('governorate__order', 'order'),
                      required=False, label='المدينة', empty_label='—')


class JobForm(forms.ModelForm):
    skills_text = forms.CharField(label='المهارات', required=False, max_length=600,
                                  help_text='افصل بينها بفاصلة، مثلاً: Excel، محاسبة، الأمين')

    class Meta:
        model = Job
        fields = ['title', 'category', 'city', 'employment_type', 'workplace', 'level', 'salary_min', 'salary_max',
                  'currency', 'deadline', 'description', 'requirements']
        widgets = {
            'deadline': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'description': forms.Textarea(attrs={'rows': 7}),
            'requirements': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = Category.objects.filter(kind=Category.JOB, is_active=True)
        self.fields['city'] = city_field()
        if self.instance.pk:
            self.initial['skills_text'] = '، '.join(self.instance.skills.values_list('name', flat=True))

    def clean(self):
        data = super().clean()
        lo, hi = data.get('salary_min'), data.get('salary_max')
        if lo and hi and lo > hi:
            self.add_error('salary_max', 'الحد الأعلى لازم يكون أكبر من الأدنى.')
        if data.get('workplace') != Job.Workplace.REMOTE and not data.get('city'):
            self.add_error('city', 'اختار المدينة (أو خلّي الوظيفة عن بعد).')
        return data

    def skill_objects(self):
        names = re.split(r'[,،\n]', self.cleaned_data.get('skills_text') or '')
        found = [Skill.from_name(n) for n in names if n.strip()]
        return [s for s in found if s][:20]


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ['name', 'logo', 'category', 'city', 'size', 'phone', 'website', 'address', 'about']
        widgets = {'about': forms.Textarea(attrs={'rows': 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['city'] = city_field()
        self.fields['category'].queryset = Category.objects.filter(kind=Category.JOB, is_active=True)

    def clean_phone(self):
        value = self.cleaned_data.get('phone')
        if not value:
            return value
        try:
            return normalize_phone(value)
        except ValidationError:
            pass
        digits = re.sub(r'[\s\-()]', '', str(value).translate(ARABIC_DIGITS))
        if not re.fullmatch(r'\+?\d{7,15}', digits):
            raise ValidationError('رقم الهاتف غير صحيح.')
        return digits


class ApplicationStatusForm(forms.ModelForm):
    status = forms.ChoiceField(label='الحالة')

    class Meta:
        model = Application
        fields = ['status', 'interview_at', 'message', 'company_note']
        widgets = {
            'interview_at': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'company_note': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [(s.value, s.label) for s in Application.COMPANY_STATUSES]
        current = self.instance.status
        if current not in Application.COMPANY_STATUSES:
            choices.insert(0, (current, self.instance.get_status_display()))
        self.fields['status'].choices = choices

    def clean(self):
        data = super().clean()
        if self.instance.status == Application.Status.WITHDRAWN and data.get('status') != Application.Status.WITHDRAWN:
            self.add_error('status', 'المتقدّم سحب طلبو.')
        if data.get('status') == Application.Status.INTERVIEW and not data.get('interview_at'):
            self.add_error('interview_at', 'حدّد موعد المقابلة.')
        return data


class MemberForm(forms.Form):
    phone = forms.CharField(label='رقم موبايل الشخص', max_length=20,
                            widget=forms.TextInput(attrs={'placeholder': '09XXXXXXXX', 'dir': 'ltr'}))
    role = forms.ChoiceField(label='الدور', choices=CompanyMember.Role.choices, initial=CompanyMember.Role.RECRUITER)

    def clean_phone(self):
        try:
            return normalize_phone(self.cleaned_data['phone'])
        except ValidationError:
            raise ValidationError('رقم الموبايل غير صحيح.')


class PayoutForm(forms.Form):
    reference = forms.CharField(label='مرجع التحويل بالبنك', max_length=80)
