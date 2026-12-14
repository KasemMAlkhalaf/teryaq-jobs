from django import template
from django.utils import timezone

register = template.Library()

TONES = {
    'open': 'ok', 'hired': 'ok', 'offered': 'ok', 'released': 'ok', 'paid': 'ok', 'done': 'ok',
    'new': 'info', 'interview': 'info', 'funded': 'info', 'submitted': 'info',
    'reviewing': 'warn', 'draft': 'warn', 'disputed': 'warn', 'owed': 'warn',
    'rejected': 'bad', 'withdrawn': 'muted', 'closed': 'muted', 'refunded': 'muted', 'cancelled': 'muted',
}


@register.filter
def money(n):
    try:
        return f'{int(n):,}'
    except (TypeError, ValueError):
        return '—'


@register.filter
def tone(status):
    return TONES.get(str(status), 'muted')


@register.filter
def ago(dt):
    if not dt:
        return ''
    secs = (timezone.now() - dt).total_seconds()
    if secs < 60:
        return 'هلق'
    if secs < 3600:
        return f'منذ {int(secs // 60)} دقيقة'
    if secs < 86400:
        return f'منذ {int(secs // 3600)} ساعة'
    days = int(secs // 86400)
    if days < 30:
        return 'مبارح' if days == 1 else f'منذ {days} يوم'
    return timezone.localtime(dt).strftime('%Y-%m-%d')


@register.filter
def salary(job):
    lo, hi, cur = job.salary_min, job.salary_max, ('ل.س' if job.currency == 'SYP' else '$')
    if lo and hi:
        return f'{lo:,} – {hi:,} {cur}'
    if lo or hi:
        return f'{(lo or hi):,} {cur}'
    return 'الراتب حسب المقابلة'
