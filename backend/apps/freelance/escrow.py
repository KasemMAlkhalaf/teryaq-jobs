"""Escrow for freelance milestones. Every state change goes through here,
under a row lock, so the API, the bank webhook and staff can't race."""
import uuid

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.notifications.models import notify

from . import bank
from .models import Milestone, Payout, Project


class EscrowError(Exception):
    pass


def _locked(milestone_id):
    return Milestone.objects.select_for_update().select_related('project__client', 'project__freelancer').get(
        pk=milestone_id)


def fund(milestone):
    """Ask the bank for a payment from the client. Returns the milestone with
    the pay link the client opens in the Teryaq Bank app."""
    with transaction.atomic():
        m = _locked(milestone.pk)
        if m.project.status != Project.Status.IN_PROGRESS:
            raise EscrowError('المشروع مو قيد التنفيذ.')
        if m.status == Milestone.Status.AWAITING_PAYMENT and m.intent_id:
            return m  # the same link again
        if m.status != Milestone.Status.PENDING:
            raise EscrowError('هالمرحلة مدفوعة أو مسكّرة.')
        if settings.TERYAQ_BANK_FAKE:
            m.intent_id, m.pay_link = f'fake_{uuid.uuid4().hex[:12]}', ''
            m.save(update_fields=['intent_id', 'pay_link'])
            _mark_funded(m)
            return m
        try:
            remote = bank.create_payment(
                settings.TERYAQ_BANK_API_KEY, amount=m.amount, reference=f'jobs-ms-{m.id}',
                description=f'ترياق جوب · {m.project.title[:60]} · {m.title[:40]}',
                idempotency_key=f'jobs-ms-{m.id}-{uuid.uuid4().hex}', metadata={'milestone': m.id})
        except bank.BankError as e:
            raise EscrowError(str(e))
        m.intent_id = remote['id']
        m.pay_link = remote.get('qr_payload') or f"teryaqpay://pay/{remote['id']}"
        m.status = Milestone.Status.AWAITING_PAYMENT
        m.save(update_fields=['intent_id', 'pay_link', 'status'])
        return m


def _mark_funded(m):
    m.status, m.funded_at = Milestone.Status.FUNDED, timezone.now()
    m.save(update_fields=['status', 'funded_at'])
    notify(m.project.freelancer, 'milestone_funded', f'انحجز مبلغ مرحلة "{m.title}"',
           f'{m.amount:,} ل.س محجوزة بترياق بنك. فيك تبلّش.', ('project', m.project_id))


def apply_bank_status(intent_id, status, amount_minor=None):
    """What the bank says about a payment (webhook or polling). Idempotent."""
    with transaction.atomic():
        m = Milestone.objects.select_for_update().select_related('project__freelancer').filter(
            intent_id=intent_id).first()
        if m is None or m.status != Milestone.Status.AWAITING_PAYMENT:
            return m
        if status == 'succeeded':
            if amount_minor is not None and int(amount_minor) != bank.to_minor(m.amount):
                return m  # not what we asked for: leave it for staff
            _mark_funded(m)
        elif status in ('expired', 'cancelled', 'failed'):
            m.status, m.intent_id, m.pay_link = Milestone.Status.PENDING, '', ''
            m.save(update_fields=['status', 'intent_id', 'pay_link'])
        return m


def refresh(milestone):
    """Ask the bank directly, for when the webhook is late."""
    if milestone.status != Milestone.Status.AWAITING_PAYMENT or not milestone.intent_id:
        return milestone
    try:
        remote = bank.get_payment(settings.TERYAQ_BANK_API_KEY, milestone.intent_id)
    except bank.BankError:
        return milestone
    return apply_bank_status(milestone.intent_id, remote.get('status'), remote.get('amount_minor')) or milestone


def cancel(milestone):
    with transaction.atomic():
        m = _locked(milestone.pk)
        if m.status not in (Milestone.Status.PENDING, Milestone.Status.AWAITING_PAYMENT):
            raise EscrowError('ما بتقدر تلغي مرحلة مدفوعة. اطلب استرجاع المبلغ.')
        if m.status == Milestone.Status.AWAITING_PAYMENT and m.intent_id and not settings.TERYAQ_BANK_FAKE:
            try:
                bank.cancel_payment(settings.TERYAQ_BANK_API_KEY, m.intent_id)
            except bank.BankError:
                pass  # it may have expired already; a late success is ignored below
        m.status = Milestone.Status.CANCELLED
        m.save(update_fields=['status'])
        return m


def submit(milestone, note, link=''):
    with transaction.atomic():
        m = _locked(milestone.pk)
        if m.status != Milestone.Status.FUNDED:
            raise EscrowError('بتسلّم بس مرحلة مبلغها محجوز.')
        m.status, m.delivery_note, m.delivery_link = Milestone.Status.SUBMITTED, note[:3000], link
        m.submitted_at, m.revision_note = timezone.now(), ''
        m.save(update_fields=['status', 'delivery_note', 'delivery_link', 'submitted_at', 'revision_note'])
    notify(m.project.client, 'milestone_submitted', f'تم تسليم "{m.title}"', 'راجع التسليم ووافق لتحويل المبلغ.',
           ('project', m.project_id))
    return m


def ask_revision(milestone, note):
    with transaction.atomic():
        m = _locked(milestone.pk)
        if m.status != Milestone.Status.SUBMITTED:
            raise EscrowError('بتطلب تعديل على مرحلة مسلّمة بس.')
        m.status, m.revision_note = Milestone.Status.FUNDED, note[:600]
        m.save(update_fields=['status', 'revision_note'])
    notify(m.project.freelancer, 'milestone_revision', f'طلب تعديل على "{m.title}"', note, ('project', m.project_id))
    return m


def release(milestone, by_staff=False):
    """The client approves (or staff decide a dispute for the freelancer):
    the money becomes owed to the freelancer, minus Teryaq's fee."""
    allowed = [Milestone.Status.SUBMITTED, Milestone.Status.DISPUTED] if by_staff else [Milestone.Status.SUBMITTED]
    if by_staff:
        allowed.append(Milestone.Status.FUNDED)
    with transaction.atomic():
        m = _locked(milestone.pk)
        if m.status not in allowed:
            raise EscrowError('ما بتقدر تحوّل مبلغ هالمرحلة هلق.')
        m.status, m.released_at = Milestone.Status.RELEASED, timezone.now()
        m.save(update_fields=['status', 'released_at'])
        fee, net = Payout.split(m.amount)
        Payout.objects.create(milestone=m, freelancer=m.project.freelancer, gross=m.amount, fee=fee, net=net)
    notify(m.project.freelancer, 'milestone_released', f'انوافق على "{m.title}"',
           f'{net:,} ل.س صارت إلك، رح توصل على محفظتك بترياق بنك.', ('project', m.project_id))
    return m


def refund(milestone, reason='', by_staff=False):
    """Money back to the client: before delivery by the client, or for a
    dispute by staff."""
    allowed = [Milestone.Status.FUNDED]
    if by_staff:
        allowed += [Milestone.Status.SUBMITTED, Milestone.Status.DISPUTED]
    with transaction.atomic():
        m = _locked(milestone.pk)
        if m.status not in allowed:
            raise EscrowError('ما بتقدر ترجّع مبلغ هالمرحلة هلق.' if not by_staff else 'المرحلة مو بحالة استرجاع.')
        if not settings.TERYAQ_BANK_FAKE:
            try:
                bank.refund(settings.TERYAQ_BANK_API_KEY, m.intent_id, m.amount, reason or 'استرجاع مرحلة',
                            idempotency_key=f'jobs-refund-{m.id}')
            except bank.BankError as e:
                raise EscrowError(str(e))
        m.status, m.refunded_at = Milestone.Status.REFUNDED, timezone.now()
        m.save(update_fields=['status', 'refunded_at'])
    for who in (m.project.client, m.project.freelancer):
        notify(who, 'milestone_refunded', f'رجع مبلغ "{m.title}" لصاحب المشروع', reason, ('project', m.project_id))
    return m


def dispute(milestone, reason):
    with transaction.atomic():
        m = _locked(milestone.pk)
        if m.status != Milestone.Status.SUBMITTED:
            raise EscrowError('الخلاف بيكون على مرحلة مسلّمة.')
        m.status, m.dispute_reason = Milestone.Status.DISPUTED, reason[:600]
        m.save(update_fields=['status', 'dispute_reason'])
    return m
