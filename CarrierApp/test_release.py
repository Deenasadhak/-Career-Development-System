from datetime import timedelta
from io import StringIO
from threading import Event
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from core.models import CollegeCourse
from .models import Discussion, Login, Student


class ReleaseTests(TestCase):
    fixtures = ['catalogue']

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = Login.objects.create_user('reader', email='reader@example.org', password='TestStudent901')
        self.student = Student.objects.create(user=self.user, full_name='Local Reader')

    def test_health_and_login_limit(self):
        self.assertEqual(self.client.get('/health/', secure=True).json()['status'], 'ok')
        for _ in range(10):
            self.client.post('/login/', {}, secure=True)
        self.assertEqual(self.client.post('/login/', {}, secure=True).status_code, 429)

    def test_recovery(self):
        result = self.client.post('/recover/', {'email': self.user.email}, secure=True)
        self.assertEqual(result.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/reset/', mail.outbox[0].body)

    @override_settings(LOCAL_PREVIEW=True)
    @patch('pywebpush.webpush')
    def test_no_outbound_push_in_preview(self, webpush):
        from .notifications import push_ready
        from .management.commands.send_reminders import push
        self.assertFalse(push_ready())
        push(self.student)
        webpush.assert_not_called()

    def test_private_export(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post('/privacy/export/', secure=True).status_code, 403)
        response = self.client.post('/privacy/export/', {'password':'TestStudent901'}, secure=True)
        self.assertEqual(response.json()['profile']['full_name'], 'Local Reader')
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertNotIn('password', response.json())

    @patch('CarrierApp.inference.requests.Session.post')
    def test_fast_guide_topics(self, model):
        self.client.force_login(self.user)
        for question, snippet in [
            ('What can I study after Commerce?', 'B.Com'),
            ('When is my next milestone?', 'roadmap'),
            ('How do I get a scholarship?', 'scholarship'),
            ('I want to learn programming', 'planner'),
            ('പ്ലസ് ടു ശേഷം', 'Assessment'),
            ('Explain my career matches', 'Assessment'),
            ('How do I compare colleges?', 'Compare'),
        ]:
            response = self.client.post('/student/assistant/ask/', {'question':question}, secure=True)
            self.assertContains(response, snippet)
        model.assert_not_called()

    def test_moderation(self):
        self.client.force_login(self.user)
        post = Discussion.objects.create(author=self.user, topic='Colleges', body='Flagged thread')
        self.client.post('/student/forum/', {'flag':post.pk}, secure=True)
        self.assertNotContains(self.client.get('/student/forum/', secure=True), 'Flagged thread')

    @override_settings(REVIEWED_ONLY=True)
    @patch('CarrierApp.inference.requests.Session.post')
    def test_reviewed(self, model):
        self.assertFalse(CollegeCourse.listed().exists())
        for _ in range(2):
            call_command('import_programmes', stdout=StringIO())
        self.assertEqual(CollegeCourse.objects.exclude(programme_source='').count(), 75)
        CollegeCourse.objects.exclude(programme_source='').update(reviewed_on=timezone.localdate())
        self.assertEqual(CollegeCourse.listed().count(), 75)
        page = self.client.get('/explore/', secure=True)
        self.assertContains(page, 'Programme source')
        self.assertNotContains(page, '50,000')
        result = self.client.post('/student/assistant/ask/', {
            'question':'Which colleges offer BCA in Ernakulam?'}, secure=True)
        self.assertContains(result, 'Poothotta')
        self.assertNotContains(result, "Stephen")
        model.assert_not_called()
        CollegeCourse.objects.update(reviewed_on=timezone.localdate()-timedelta(days=366))
        self.assertFalse(CollegeCourse.listed().exists())

    @override_settings(AI_WAIT_SECONDS=0.05)
    @patch('CarrierApp.inference.requests.Session.post')
    def test_slow_response(self, model):
        from .inference import slot
        release = Event()
        def delayed(*args, **kwargs):
            release.wait(4)
            yield b'{"message":{"content":"Completed"},"done":true}'
        model.return_value.__enter__.return_value.iter_lines.side_effect = delayed
        data = {'question':'Help me plan a portfolio', 'detail':'yes'}
        url = '/student/assistant/ask/'
        try:
            self.assertEqual(self.client.post(url, data, secure=True).status_code, 202)
            response = self.client.post(url, dict(data, question='A different request'), secure=True)
            self.assertContains(response, 'busy')
        finally:
            release.set()
            if slot.acquire(timeout=4):
                slot.release()
        self.assertContains(self.client.post(url, dict(data, poll='yes'), secure=True), 'Completed')
        self.assertEqual(model.call_count, 1)


    def test_new_student_and_profile_defaults(self):
        self.client.force_login(self.user)
        centre = self.client.get('/student/assessments/', secure=True)
        self.assertContains(centre, 'Start · Career interests')
        self.assertNotContains(centre, 'View career report')
        self.client.post('/student/profile/edit/', {'twelfth_percentage': '125'}, secure=True)
        self.student.refresh_from_db()
        self.assertIsNone(self.student.twelfth_percentage)
        self.student.stream_12th = 'Commerce'
        self.student.twelfth_percentage = 82
        self.student.save()
        page = self.client.get('/recommend/', secure=True)
        self.assertEqual(page.context['form_data']['stream'], 'Commerce')
        self.assertEqual(page.context['form_data']['percentage'], 82)
        self.client.post('/student/assessments/interest/', {f'q{i}': 3 for i in range(15)}, secure=True)
        report = self.client.get('/student/results/', secure=True)
        self.assertContains(report, 'Next · Logical reasoning')
        self.assertFalse(report.context['matches'][0]['warning'])

    @override_settings(REVIEWED_ONLY=True)
    def test_programme_shortlist(self):
        call_command('import_programmes', stdout=StringIO())
        CollegeCourse.objects.exclude(programme_source='').update(reviewed_on=timezone.localdate())
        self.client.force_login(self.user)
        self.student.stream_12th = 'Commerce'
        self.student.save()
        dashboard = self.client.get('/student/dashboard/', secure=True)
        self.assertTrue(dashboard.context['top_recommendations'])
        item = CollegeCourse.listed().filter(course__name__startswith='BCA').first()
        page = self.client.get('/explore/', {'course': item.course.course_id}, secure=True)
        self.assertContains(page, 'Save course &amp; college')
        for college in page.context['colleges']:
            self.assertEqual({r.course_id for r in college.listings}, {item.course_id})
        url = '/student/saved/'
        for _ in range(2):
            self.client.post(url, {'programme': item.pk}, secure=True)
        self.assertEqual(len(self.client.get(url, secure=True).context['programmes']), 1)
        second = Login.objects.create_user('secondreader', email='second@example.org')
        Student.objects.create(user=second, full_name='Second Reader')
        self.client.force_login(second)
        self.assertFalse(self.client.get(url, secure=True).context['programmes'])
        self.client.force_login(self.user)
        self.client.post(url, {'programme': item.pk, 'remove': ''}, secure=True)
        self.assertFalse(self.client.get(url, secure=True).context['programmes'])
