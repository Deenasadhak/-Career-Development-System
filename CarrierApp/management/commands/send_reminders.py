import logging
import time
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.mail import send_mail
from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.urls import reverse
from django.utils import timezone

from ...milestones import active_plans
from ...models import ReminderDelivery, ReminderPreference
from ...notifications import push_ready

logger = logging.getLogger(__name__)


def digest(pref, day):
    lines = []
    for plan in active_plans(pref.student):
        for row in plan['rows']:
            if row['done']:
                continue
            delta = (row['due'] - day).days
            if delta > 0 and delta != pref.lead:
                continue
            if delta == 0 and not pref.due_today:
                continue
            if delta < 0 and (not pref.overdue or (-delta - 1) % pref.overdue):
                continue
            status = 'Overdue' if delta < 0 else 'Due today' if not delta else f'Due in {delta} days'
            lines.append(f"{plan['role']} • {row['title']} — {status} ({row['due']:%d %b %Y})")
            lines.extend(f'• {task}' for _, task, checked in row['tasks'] if not checked)
            lines.append('')
    return '\n'.join(lines)


def deliver(student, day, channel, send):
    entry, created = ReminderDelivery.objects.get_or_create(student=student, day=day, channel=channel)
    if not created:
        now = timezone.now()
        if not ReminderDelivery.objects.filter(
            pk=entry.pk, sent=False, attempts__lt=4, claimed__lt=now-timedelta(minutes=30)
        ).update(claimed=now, attempts=entry.attempts+1):
            return
    try:
        send()
    except Exception as exc:
        logger.warning('Reminder delivery %d failed (%s)', entry.pk, type(exc).__name__)
    else:
        entry.sent = True
        entry.save(update_fields=['sent'])


def push(device):
    if settings.LOCAL_PREVIEW:
        logger.info('Local preview: skipped outbound browser push for device %s', device.pk)
        return
    from pywebpush import webpush, WebPushException
    try:
        webpush(subscription_info={'endpoint': device.endpoint, 'keys': device.keys},
                data='Open My roadmaps to review your pending tasks.',
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={'sub': settings.VAPID_CONTACT}, ttl=3600, timeout=15)
    except WebPushException as exc:
        if exc.response is not None and exc.response.status_code in (404, 410):
            device.delete()
        raise


def run_once():
    local = timezone.now().astimezone(ZoneInfo('Asia/Kolkata'))
    day = local.date()
    ReminderDelivery.objects.filter(day__lt=day-timedelta(days=30)).delete()
    prefs = ReminderPreference.objects.filter(
        hour__lte=local.hour, student__user__is_active=True
    ).select_related('student__user').prefetch_related('student__push_devices')
    for pref in prefs.iterator(chunk_size=100):
        student = pref.student
        email = pref.email and student.user.email and (
            settings.EMAIL_HOST or not settings.EMAIL_BACKEND.endswith('smtp.EmailBackend'))
        devices = list(student.push_devices.all()) if push_ready() else []
        if not email and not devices:
            continue
        body = digest(pref, day)
        if not body:
            continue
        if email:
            if not student.user.is_email_verified and settings.EMAIL_BACKEND.endswith('smtp.EmailBackend'):
                body = 'You have pending career roadmap tasks. Sign in to view your private checklist.\n'
            body += ('\nMy roadmaps ' + settings.SITE_URL + reverse('roadmaps') +
                     '\nChange or stop reminders ' + settings.SITE_URL + reverse('reminder_preferences'))

            def send():
                if not send_mail('Your career roadmap reminders', body, None, [student.user.email]):
                    raise RuntimeError('Message was not accepted')
            deliver(student, day, 'email', send)
        for device in devices:
            deliver(student, day, f'push-{device.pk}', lambda d=device: push(d))


class Command(BaseCommand):
    help = 'Send scheduled roadmap reminders once or poll every five minutes.'

    def add_arguments(self, parser):
        parser.add_argument('--watch', action='store_true')

    def handle(self, *args, **options):
        while True:
            close_old_connections()
            run_once()
            cache.set("reminders:heartbeat", True, 900)
            if not options['watch']:
                return
            time.sleep(300)
