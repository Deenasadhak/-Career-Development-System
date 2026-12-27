from unittest.mock import patch

from django.test import TestCase

from .guidance import BANK, metrics
from .models import GuidanceProfile, Login, Student


class GuidanceTests(TestCase):
    fixtures = ['catalogue', 'questions']

    def setUp(self):
        self.user = Login.objects.create_user('reader', email='reader@example.org')
        self.student = Student.objects.create(user=self.user, full_name='Reader')
        self.client.force_login(self.user)


    @patch.dict("os.environ", PATHWAYS_AI_TOKEN="unit-test")
    @patch("CarrierApp.cloud.requests.post")
    def test_cloud_ai(self, post):
        from django.core.cache import cache
        cache.clear()
        with self.settings(HOSTED_DEMO=True):
            url = "/student/assistant/ask/"
            self.client.post('/student/assessments/interest/', {f'q{i}': 3 for i in range(15)}, secure=True)
            post.return_value.status_code = 200
            post.return_value.json.return_value = {"text": "Compare these roles."}
            response = self.client.post(url, {"report": "yes"}, secure=True)
            self.assertContains(response, "AI guide")
            self.assertNotIn("reader@example.org", str(post.call_args))
            self.assertIn("%", str(post.call_args))
            self.client.post(url, {"report": "yes"}, secure=True)
            self.assertEqual(post.call_count, 1)
            post.return_value.status_code = 503
            question = {"question": "How to practise? reader@example.org", "detail": "yes"}
            self.assertContains(self.client.post(url, question, secure=True), "AI unavailable")
            self.assertNotIn("reader@example.org", str(post.call_args))
            self.client.logout()
            self.assertEqual(self.client.post(url, {"report":"yes"}, secure=True).status_code, 403)
        cache.clear()

    def test_suggestion_matches_report(self):
        url = '/student/explore-career-ajax/'
        self.assertIn('Complete an assessment', self.client.get(url, secure=True).json()['message'])
        self.client.post('/student/assessments/interest/', {f'q{i}': 2 for i in range(15)}, secure=True)
        top = self.client.get('/student/results/', secure=True).context['matches'][0]
        result = self.client.get(url, secure=True).json()
        self.assertEqual(result['match_percent'], top['percent'])
        self.assertEqual(result['course_name'], top['course'].name)
        self.assertEqual(result['warning'], top['warning'])
        self.assertEqual(result['career_path_id'], top['path'].pk)
        self.assertEqual(result['colleges'], [
            dict(name=o.college.name, district=o.college.district,
                 type=o.college.college_type, rank=o.college.nirf_state_rank)
            for o in top['offers']])
        with patch('CarrierApp.guidance.rankings', return_value=[]):
            result = self.client.get(url, secure=True).json()
            self.assertFalse(result['success'])
            self.assertIn('Course finder', result['message'])

    def test_guide_counts_only_listed_courses(self):
        from django.utils import timezone
        from core.models import College, CollegeCourse, Course
        course = Course.after_school().first()
        CollegeCourse.objects.update(is_active=False)
        for college in College.objects.all()[:2]:
            CollegeCourse.objects.update_or_create(
                college=college, course=course,
                defaults=dict(is_active=True, programme_source='https://example.org/course',
                              reviewed_on=timezone.localdate()))
        self.assertEqual(CollegeCourse.listed().count(), 2)
        self.assertContains(self.client.get('/', secure=True), 'Explore 1 listed course in Course finder')
        CollegeCourse.objects.update(is_active=False)
        self.assertContains(self.client.get('/', secure=True), 'while listings are unavailable')

    def test_sections(self):
        self.assertEqual(sum(map(len, BANK.values())), 120)
        for slug, rows in BANK.items():
            url = f'/student/assessments/{slug}/'
            self.assertEqual(self.client.get(url, secure=True).status_code, 200)
            self.assertEqual(self.client.post(url, {f'q{i}': 0 for i in range(len(rows))},
                                              secure=True).status_code, 302)
        plan = GuidanceProfile.objects.get(student=self.student)
        self.assertEqual(len(plan.sections), 8)
        self.assertEqual(metrics(plan)['Artistic'], 0)
        self.assertContains(self.client.get('/student/results/', secure=True), 'AI evaluation')

    def test_resume_and_invalid_answer(self):
        url = '/student/assessments/technical/'
        self.client.post(url, {'later': '1', 'q0': '0'}, secure=True)
        self.assertContains(self.client.get(url, secure=True), 'value="0" checked')
        self.assertEqual(self.client.post(url, {'q0': 99}, secure=True).status_code, 400)
        self.assertEqual(GuidanceProfile.objects.get().drafts['technical'], {'q0': 0})

    def test_saved_is_private(self):
        url = '/student/saved/'
        self.client.post(url, {'path': 1, 'note': 'Compare the fees'}, secure=True)
        self.assertContains(self.client.get(url, secure=True), 'Compare the fees')
        student = Login.objects.create_user('other', email='other@example.org')
        Student.objects.create(user=student)
        self.client.force_login(student)
        self.assertNotContains(self.client.get(url, secure=True), 'Compare the fees')

    def test_interest_changes_ranking(self):
        url = '/student/assessment/'
        from .models import Question
        choices = [list(q.options.order_by('pk')) for q in Question.objects.order_by('pk')]
        roles = []
        for position in range(4):
            self.client.post(url, {f'question_{options[position].question_id}': options[position].pk
                                   for options in choices}, secure=True)
            roles.append(self.client.get('/student/results/', secure=True).context['matches'][0]['role'])
        self.assertEqual(len(set(roles)), 4)

    @patch('CarrierApp.inference.requests.Session.post')
    def test_model_offline(self, post):
        import requests
        post.side_effect = requests.ConnectionError()
        response = self.client.post('/student/assistant/ask/', {'question': 'What can I study?', 'detail':'yes'}, secure=True)
        self.assertContains(response, 'AI is offline')
        self.assertEqual(post.call_args.args[0], 'http://127.0.0.1:11434/api/chat')

    def test_forum_and_deadlines(self):
        from .models import Discussion
        self.client.post('/student/forum/', {'body': 'Which course?', 'category': 'Courses'}, secure=True)
        post = Discussion.objects.get()
        self.client.post('/student/forum/', {'parent': post.pk, 'body': 'Compare options'}, secure=True)
        self.client.post('/student/forum/', {'vote': post.pk}, secure=True)
        self.assertEqual(post.votes.count(), 1)
        self.assertContains(self.client.get('/student/forum/', secure=True), 'Compare options')
        self.client.post('/student/reminders/', {'title': 'Application', 'due': '2027-01-22'}, secure=True)
        self.assertContains(self.client.get('/student/dashboard/', secure=True), 'Application')
        item = self.student.deadlines.get()
        other = Login.objects.create_user('another', email='one@example.org')
        Student.objects.create(user=other)
        self.client.force_login(other)
        self.assertEqual(self.client.post('/student/reminders/', {'remove':item.pk}, secure=True).status_code, 404)
        self.assertTrue(self.student.deadlines.exists())

    @patch('CarrierApp.inference.requests.Session.post')
    def test_local_report_and_cache(self, post):
        self.client.post('/student/assessments/interest/', {f'q{i}': 3 for i in range(15)}, secure=True)
        post.return_value.__enter__.return_value.iter_lines.return_value = [
            b'{"message":{"content":"A "}}', b'{"message":{"content":"test"},"done":true}']
        url = '/student/assistant/ask/'
        response = self.client.post(url, {'report': 'yes'}, secure=True)
        self.assertEqual(response.content, b'A test')
        self.assertEqual(self.client.post(url, {'report': 'yes'}, secure=True).content, b'A test')
        self.assertEqual(post.call_count, 1)
        self.assertNotIn('reader@example.org', str(post.call_args))

    def test_report_has_bounded_matches_and_individual_plans(self):
        from .guidance import summary, LABELS, RIASEC
        from .report import prepare
        plan = GuidanceProfile.objects.create(student=self.student, sections={'interest': [4] * 15})
        plan.student.stream_12th = 'Science'
        data = prepare(summary(plan), LABELS, RIASEC)
        self.assertEqual(len(data['matches']), 3)
        for item in data['matches']:
            self.assertLessEqual(item['percent'], 100)
            self.assertEqual(item['coverage'], 2)
            self.assertEqual(item['base_score'], 100)
            self.assertEqual(len(item['roadmap']), 4)
        self.assertEqual(len({m['roadmap'][1][2] for m in data['matches']}), 3)
        page = self.client.get('/student/results/', secure=True)
        self.assertContains(page, 'class="timeline"', count=3)
        self.assertContains(page, 'How are these scores calculated?')

    def start_path(self):
        from datetime import timedelta
        from .milestones import today
        from .guidance import summary
        plan = GuidanceProfile.objects.create(student=self.student, sections={'interest': [4]*15})
        path = summary(plan)['matches'][0]['path'].pk
        base = f'/student/roadmaps/{path}/'
        response = self.client.post(base+'update/', {'start': today()-timedelta(days=6)}, secure=True)
        self.assertEqual(response.status_code, 302)
        return base

    def test_roadmap_persistence_and_undo(self):
        base = self.start_path()
        for i in range(8):
            r = self.client.post(base+'update/', {'task':i, 'done':1}, secure=True,
                                 HTTP_X_REQUESTED_WITH='XMLHttpRequest')
            self.assertContains(r, f'{i+1} of 8 tasks')
        self.assertContains(self.client.get('/student/roadmaps/', secure=True), '100%')
        self.assertNotContains(self.client.get('/student/reminders/', secure=True), 'Due in 7 days')
        self.client.post(base+'update/', {'task':0, 'done':0}, secure=True)
        self.assertContains(self.client.get('/student/results/', secure=True), '7 of 8 tasks')
        self.assertContains(self.client.get('/student/dashboard/', secure=True), 'Due in 7 days')

    def test_calendar_and_reminders(self):
        base = self.start_path()
        self.assertContains(self.client.get(base+'calendar/', secure=True), 'TRIGGER:-P7D', count=4)
        self.assertContains(self.client.get('/student/reminders/', secure=True), 'Due in 7 days')
        for task in [0,1]:
            self.client.post(base+'update/', {'task':task,'done':1}, secure=True)
        self.assertContains(self.client.get(base+'calendar/', secure=True), 'BEGIN:VEVENT', count=3)
        self.assertNotContains(self.client.get('/student/reminders/', secure=True), 'Due in 7 days')

    def test_private_roadmaps(self):
        base = self.start_path()
        self.assertEqual(self.client.post(base+'update/', {'task':9,'done':1}, secure=True).status_code,400)
        other = Login.objects.create_user('stranger',email='other@example.org')
        Student.objects.create(user=other)
        self.client.force_login(other)
        self.assertEqual(self.client.get(base+'calendar/', secure=True).status_code,404)
        self.assertEqual(self.client.post(base+'update/', {'task':0,'done':1}, secure=True).status_code,404)
        self.assertEqual(self.student.roadmaps.get().completed, [])
