from unittest.mock import patch

import requests
from django.core.cache import cache
from django.test import TestCase, override_settings

from .models import Login, Student


@override_settings(REVIEWED_ONLY=False)
class AssistantTests(TestCase):
    fixtures = ['catalogue']
    url = '/student/assistant/ask/'

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_guest(self):
        self.assertContains(self.client.get('/', secure=True), 'Ask AI')
        self.assertEqual(self.client.post(self.url, {'report':'yes'}, secure=True).status_code, 403)
        self.assertEqual(self.client.get(self.url, secure=True).status_code, 405)

    @patch('CarrierApp.inference.requests.Session.post', side_effect=requests.ConnectionError)
    def test_offline_and_limit(self, post):
        for _ in range(4):
            response = self.client.post(self.url, {'question':'BCA', 'detail':'yes'}, secure=True)
            self.assertContains(response, 'AI is offline')
            self.assertContains(response, 'Bachelor of Computer Applications')
        self.assertEqual(self.client.post(self.url, {'question':'BCA', 'detail':'yes'}, secure=True).status_code, 429)
        self.assertEqual(post.call_count, 4)

    @patch('CarrierApp.inference.requests.Session.post')
    def test_context(self, post):
        user = Login.objects.create_user('student', email='private@example.org')
        Student.objects.create(user=user, full_name='Secret Name', stream_12th='Commerce')
        self.client.force_login(user)
        post.return_value.__enter__.return_value.iter_lines.return_value = [b'{"message":{"content":"Hello"},"done":true}']
        response = self.client.post(self.url, {'question':'Compare BCA and BBA', 'page':'recommend',
                                               'previous':'Hello', 'reply':'Hi', 'detail':'yes'}, secure=True)
        self.assertEqual(response.content, b'Hello')
        messages = post.call_args.kwargs['json']['messages']
        self.assertEqual(len(messages), 4)
        for item in ('BCA', 'BBA', 'Course finder', 'Stream: Commerce'):
            self.assertIn(item, messages[0]['content'])
        self.assertNotIn('private@example.org', str(messages))
        self.assertNotIn('Secret Name', str(messages))

    def test_explore_before_marks(self):
        page = self.client.post('/recommend/', {'stream':'Commerce'}, secure=True)
        self.assertNotContains(page, 'name="percentage" required')
        self.assertContains(page, 'View options')
        self.assertContains(page, 'BCA')
        self.assertNotContains(page, 'After UG')
        self.assertContains(page, 'BA LLB')
        self.assertContains(page, 'Ask AI')

