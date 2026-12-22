import base64
import json
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from pywebpush import WebPushException
from requests import Response

from .management.commands.send_reminders import digest, run_once
from .milestones import today
from .models import Login, Student, ReminderPreference, RoadmapProgress, PushDevice


@override_settings(LOCAL_PREVIEW=False, EMAIL_HOST="smtp.example.org", VAPID_PUBLIC_KEY='key', VAPID_PRIVATE_KEY='test', VAPID_CONTACT='mailto:a@example.org')
class ReminderTests(TestCase):
    fixtures = ['catalogue']

    def setUp(self):
        self.user = Login.objects.create_user('reader', email='reader@example.org')
        self.student = Student.objects.create(user=self.user, full_name='Reader')
        self.client.force_login(self.user)
        self.pref = ReminderPreference.objects.create(student=self.student, hour=0)
        path = RoadmapProgress._meta.get_field('path').related_model.objects.first()
        self.plan = RoadmapProgress.objects.create(
            student=self.student, path=path, started=today()-timedelta(days=6),
            stages=[['Finished task', 'Open task'], ['A', 'B'], ['C', 'D'], ['E', 'F']], completed=[0])
        self.url = '/student/reminders/preferences/'

    def test_save_and_schedule(self):
        self.assertContains(self.client.get(self.url, secure=True), 'Browser push')
        self.client.post(self.url, dict(lead=3, overdue=7, hour=8, email='on'), secure=True)
        self.pref.refresh_from_db()
        self.assertEqual((self.pref.hour, self.pref.lead, self.pref.overdue), (8, 3, 7))
        self.assertTrue(self.pref.email)
        self.assertFalse(self.pref.due_today)
        self.assertFalse(digest(self.pref, today()))
        self.assertIn('Open task', digest(self.pref, today()+timedelta(days=4)))
        self.assertFalse(digest(self.pref, today()+timedelta(days=7)))
        self.assertIn('Overdue', digest(self.pref, today()+timedelta(days=8)))
        self.assertFalse(digest(self.pref, today()+timedelta(days=9)))
        self.assertIn('Overdue', digest(self.pref, today()+timedelta(days=15)))
        self.client.post(self.url, dict(lead=3, overdue=7, hour=30), secure=True)
        self.pref.refresh_from_db()
        self.assertEqual(self.pref.hour, 8)

    def test_delivery(self):
        run_once()
        self.assertFalse(mail.outbox)
        self.pref.email = True
        self.pref.save()
        run_once()
        run_once()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertIn('Open task', mail.outbox[0].body)
        self.assertNotIn('Finished task', mail.outbox[0].body)
        self.plan.completed = [0, 1]
        self.plan.save()
        self.assertFalse(digest(self.pref, today()))

    @patch('pywebpush.webpush')
    def test_push(self, send):
        url = '/student/reminders/device/'
        encode = lambda data: base64.urlsafe_b64encode(data).decode().rstrip('=')
        data = dict(endpoint='https://localhost/private', action='enable',
                    keys=json.dumps(dict(auth=encode(bytes(16)), p256dh=encode(b'\x04'+bytes(64)))))
        self.assertEqual(self.client.post(url, data, secure=True).status_code, 400)
        data['endpoint'] = 'https://fcm.googleapis.com/fcm/send/token'
        self.assertTrue(self.client.post(url, data, secure=True).json()['enabled'])
        run_once()
        run_once()
        send.assert_called_once()
        self.client.post(url, {'action': 'clear'}, secure=True)
        self.assertFalse(PushDevice.objects.exists())

    @patch('pywebpush.webpush')
    def test_expired(self, send):
        PushDevice.objects.create(student=self.student, endpoint='https://fcm.googleapis.com/fcm/send/test', keys={})
        response = Response()
        response.status_code = 410
        send.side_effect = WebPushException('expired', response=response)
        run_once()
        self.assertFalse(PushDevice.objects.exists())

    @patch('requests.sessions.Session.send')
    def test_push_transport(self, transport):
        from py_vapid import Vapid
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

        subscriber = Vapid()
        subscriber.generate_keys()
        key = subscriber.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        encode = lambda value: base64.urlsafe_b64encode(value).decode().rstrip('=')
        PushDevice.objects.create(student=self.student, endpoint='https://fcm.googleapis.com/fcm/send/test',
                                  keys={'auth': encode(bytes(16)), 'p256dh': encode(key)})
        response = Response()
        response.status_code = 201
        transport.return_value = response
        with self.settings(VAPID_PRIVATE_KEY=subscriber):
            run_once()
        transport.assert_called_once()
        self.assertIn('Authorization', transport.call_args.args[0].headers)
