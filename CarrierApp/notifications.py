import base64
import json
import re

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import PushDevice, ReminderPreference, Student


class Preferences(forms.ModelForm):
    class Meta:
        model = ReminderPreference
        fields = ['email', 'lead', 'due_today', 'overdue', 'hour']


def push_ready():
    return not settings.LOCAL_PREVIEW and bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY and settings.VAPID_CONTACT)


@login_required
def preferences(request):
    student = get_object_or_404(Student, user=request.user)
    pref, _ = ReminderPreference.objects.get_or_create(student=student)
    form = Preferences(request.POST if request.method == 'POST' else None, instance=pref)
    preview = settings.EMAIL_BACKEND.endswith('filebased.EmailBackend')
    email_available = bool(request.user.email and (settings.EMAIL_HOST or preview))
    if request.method == 'POST' and form.is_valid():
        if form.cleaned_data['email'] and not email_available:
            form.add_error('email', 'Email delivery is unavailable.')
        else:
            form.save()
            messages.success(request, 'Reminder preferences saved.')
            return redirect('reminder_preferences')
    return render(request, 'preferences.html', {
        'form': form, 'preview': preview, 'email_available': email_available,
        'public_key': settings.VAPID_PUBLIC_KEY if push_ready() else '',
        'devices': student.push_devices.count(),
    })


# Only send to browser vendor push gateways. Never accept arbitrary webhook URLs.
GATEWAY = re.compile(
    r'https://(?:fcm\.googleapis\.com/(?:fcm/send|wp/[^/]+)|'
    r'updates\.push\.services\.mozilla\.com/wpush/v[12]|'
    r'(?:[a-z0-9-]+\.)?push\.apple\.com|'
    r'[a-z0-9-]+\.notify\.windows\.com/w)/[A-Za-z0-9_./:=?&%+-]+'
)


@login_required
@require_POST
def device(request):
    student = get_object_or_404(Student, user=request.user)
    action = request.POST.get('action')
    if action == 'clear':
        student.push_devices.all().delete()
        return redirect('reminder_preferences')
    endpoint = request.POST.get('endpoint', '')
    if not endpoint or len(endpoint) > 2048:
        return JsonResponse({'error': 'Invalid device.'}, status=400)
    own = student.push_devices.filter(endpoint=endpoint)
    if action == 'status':
        return JsonResponse({'enabled': own.exists()})
    if action == 'remove':
        own.delete()
        return JsonResponse({'enabled': False})
    if action != 'enable' or not push_ready() or not GATEWAY.fullmatch(endpoint):
        return JsonResponse({'error': 'This push service is unavailable.'}, status=400)
    try:
        keys = json.loads(request.POST['keys'])
        for key, size in [('auth', 16), ('p256dh', 65)]:
            value = base64.b64decode(keys[key] + '==', altchars=b'-_', validate=False)
            if len(value) != size or (key == 'p256dh' and value[0] != 4):
                raise ValueError
    except (KeyError, ValueError, TypeError):
        return JsonResponse({'error': 'Invalid subscription.'}, status=400)
    if student.push_devices.count() >= 8 and not own.exists():
        return JsonResponse({'error': 'Remove old devices first.'}, status=400)
    PushDevice.objects.update_or_create(endpoint=endpoint, defaults={
        'student': student, 'keys': {k: keys[k] for k in ('p256dh', 'auth')}})
    ReminderPreference.objects.get_or_create(student=student)
    return JsonResponse({'enabled': True})
