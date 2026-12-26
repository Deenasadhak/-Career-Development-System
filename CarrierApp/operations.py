"""Local deployment checks and student account controls."""
import logging

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import DatabaseError, connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.cache import add_never_cache_headers
from django.utils.crypto import salted_hmac
from django.views.decorators.http import require_GET, require_POST

from .models import Discussion, GuidanceProfile, ReminderPreference, Student

logger = logging.getLogger(__name__)


class RequestPolicy:
    rules = {'login': 10, 'register': 6, 'password_reset': 4, 'forum': 20, 'export_data': 5, 'password_reset_confirm': 10}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if settings.HOSTED_DEMO or request.user.is_authenticated or request.method == 'POST':
            add_never_cache_headers(response)
        response['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        return response

    def process_view(self, request, view, args, kwargs):
        if request.method != 'POST':
            return None
        route = request.resolver_match.url_name
        if route not in self.rules:
            return None
        identity = ('user-' + str(request.user.pk) if request.user.is_authenticated
                    else request.META.get('REMOTE_ADDR', 'local'))
        key = 'rate:' + salted_hmac('pathways', route + ':' + identity).hexdigest()
        if cache.add(key, 1, 60):
            return None
        try:
            count = cache.incr(key)
        except ValueError:
            return None
        if count > self.rules[route]:
            logger.warning('Request limit reached for %s', route)
            return HttpResponse('Too many attempts. Try again in a minute.', status=429,
                                headers={'Retry-After': '60'})


@require_GET
def live(request):
    # Frequent platform probes must not keep a sleeping database running.
    return JsonResponse({'status': 'live'})


@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        Student.objects.exists()
        cache.get('service-probe')
    except (DatabaseError, OSError):
        logger.error('Database or cache health check failed')
        return JsonResponse({'status': 'unavailable'}, status=503)
    return JsonResponse({'status': 'ok'})


def privacy(request):
    return render(request, 'privacy.html')


@login_required
@require_POST
def export(request):
    student = get_object_or_404(Student, user=request.user)
    if not request.user.check_password(request.POST.get('password', '')):
        return HttpResponse('Check your password and try again.', status=403)
    data = {
        'username': request.user.username, 'account_email': request.user.email,
        'profile': Student.objects.filter(pk=student.pk).values().get(),
        'assessment': GuidanceProfile.objects.filter(student=student).values().first(),
        'quiz': list(student.marks.values()), 'roadmaps': list(student.roadmaps.values()),
        'reminders': list(student.deadlines.values()),
        'preferences': ReminderPreference.objects.filter(student=student).values().first(),
        'forum': list(Discussion.objects.filter(author=request.user).values('body', 'topic', 'created')),
    }
    return JsonResponse(data, headers={'Content-Disposition': 'attachment; filename="my-pathways.json"'})



def deployment_context(request):
    from django.conf import settings
    return {'hosted_demo': settings.HOSTED_DEMO}
