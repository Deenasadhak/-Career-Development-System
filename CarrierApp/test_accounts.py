from unittest.mock import patch
from django.db import IntegrityError
from django.test import TestCase, Client
from .models import Login, Student


class Accounts(TestCase):
    data = dict(username='anita', full_name='Anita Paul', email='a@example.org',
                password='Lemon!87Jigsaw', confirm_password='Lemon!87Jigsaw')

    def test_public_pages(self):
        for url in ['/', '/register/', '/login/']:
            self.assertEqual(self.client.get(url, secure=True).status_code, 200)

    def test_signup(self):
        self.assertRedirects(self.client.post('/register/', self.data, secure=True),
                             '/', fetch_redirect_response=False)
        self.assertEqual(Student.objects.get().user.username, 'anita')
        for url in ['/explore/', '/student/dashboard/', '/careers/', '/student/profile/edit/']:
            self.assertEqual(self.client.get(url, secure=True).status_code, 200)

    def test_invalid_email(self):
        self.client.post('/register/', dict(self.data, email='bad'), secure=True)
        self.assertFalse(Login.objects.exists())

    def test_atomic_signup(self):
        with patch.object(Student.objects, 'get_or_create', side_effect=IntegrityError):
            self.client.post('/register/', self.data, secure=True)
        self.assertFalse(Login.objects.exists())

    def test_login_and_logout(self):
        Login.objects.create_user('anita', password=self.data['password'])
        response = self.client.post('/login/?next=https://example.org/', self.data, secure=True)
        self.assertEqual(response.url, '/')
        self.assertEqual(self.client.get('/logout/', secure=True).status_code, 405)
        self.assertEqual(self.client.post('/logout/', secure=True).status_code, 302)

    def test_csrf(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post('/register/', self.data, secure=True).status_code, 403)

class Assessment(TestCase):
    fixtures = ['catalogue', 'questions']

    def test_retake(self):
        from .models import Question, Mark
        user = Login.objects.create_user('alex')
        student = Student.objects.create(user=user, full_name='Alex')
        self.client.force_login(user)
        url = '/student/assessment/'
        self.assertEqual(self.client.get(url, secure=True).status_code, 200)
        answers = {f'question_{q.pk}': q.options.filter(is_correct=True).first().pk
                   for q in Question.objects.all()}
        response = self.client.post(url, answers, secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(response.url, secure=True).status_code, 200)
        before = Mark.objects.get(student=student)
        self.client.get(url + 'retake/', secure=True)
        answers['question_1'] = answers['question_2']
        self.assertEqual(self.client.post(url, answers, secure=True).status_code, 400)
        self.assertEqual(Mark.objects.get(pk=before.pk).mark, before.mark)

    def test_course_search_and_roadmap(self):
        from core.models import CareerPath, Course
        user = Login.objects.create_user('maya')
        Student.objects.create(user=user, full_name='Maya', place='Kochi', phone='9800000000',
                               district='Ernakulam', stream_12th='Science', twelfth_percentage=92)
        self.client.force_login(user)
        course = Course.objects.first()
        response = self.client.post('/recommend/', dict(stream=course.stream,
            interest=course.discipline, percentage='95', district=''), secure=True)
        self.assertContains(response, 'Course matches')
        path = CareerPath.objects.first()
        response = self.client.get(f'/generate-roadmap/{path.pk}/', secure=True)
        self.assertIn('content', response.json())

class NavigationTests(TestCase):
    def test_guide_and_catalogue(self):
        self.assertContains(self.client.get('/', secure=True), 'Which course should I take?')
        self.assertContains(self.client.get('/recommend/', secure=True), 'Find a course')
        self.assertContains(self.client.get('/explore/', secure=True), 'College directory')
        self.assertEqual(self.client.get('/student/dashboard/', secure=True).status_code, 302)

    def test_resume_tool(self):
        Login.objects.create_user('student', password='pass123456')
        response = self.client.post('/login/?next=/student/assessments/',
                                    {'username':'student','password':'pass123456'}, secure=True)
        self.assertEqual(response.url, '/student/assessments/')
        self.assertContains(self.client.get('/', secure=True), 'Dashboard')
