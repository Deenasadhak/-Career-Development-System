"""Local assessment, career matching and private study plan."""
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.models import CareerPath, College, CollegeCourse
from .models import GuidanceProfile, Mark, Student

BANK = json.loads(Path(__file__).with_name('assessment_bank.json').read_text(encoding='utf8'))
LABELS = dict(logical='Logical reasoning', quantitative='Quantitative skills',
              verbal='Verbal ability', technical='Technology', arts='Art and design',
              interest='Career interests', personality='Work style', values='Work values')
RIASEC = dict(R='Practical', I='Investigative', A='Artistic', S='Social',
              E='Enterprising', C='Organised')
SCALE = ['Strongly disagree', 'Disagree', 'Neutral', 'Agree', 'Strongly agree']
# Interest codes, related skill, work preference and a low-cost experiment.
PROFILES = {
    1: ('IR', 'technical', 'growth', 'Build a tiny web app that solves a school problem.'),
    2: ('RI', 'technical', 'growth', 'Simulate a traffic light in a circuit simulator.'),
    3: ('RC', 'quantitative', 'teamwork', 'Sketch a floor plan and estimate material costs.'),
    5: ('RI', 'logical', 'stability', 'Chart a household energy budget.'),
    7: ('IA', 'technical', 'independence', 'Create a personal portfolio page.'),
    9: ('SI', 'logical', 'helping_society', 'Interview a doctor about training and daily work.'),
    11: ('IC', 'quantitative', 'stability', 'Ask a pharmacist about accuracy and record keeping.'),
    13: ('SR', 'verbal', 'teamwork', 'Talk to a nursing student about clinical placements.'),
    14: ('RE', 'technical', 'independence', 'Track growth and costs in a small garden.'),
    15: ('RI', 'logical', 'environment', 'Explore a local marine conservation project.'),
    16: ('AR', 'arts', 'creativity', 'Sketch a more accessible classroom.'),
    20: ('CE', 'quantitative', 'stability', 'Build a monthly budget spreadsheet.'),
    21: ('ES', 'verbal', 'power', 'Pitch a small project and gather feedback.'),
    22: ('CI', 'quantitative', 'wealth', 'Reconcile a sample ledger.'),
    24: ('IE', 'quantitative', 'growth', 'Chart public price data and explain the trend.'),
    25: ('AS', 'verbal', 'creativity', 'Write a short feature about a local issue.'),
    27: ('EC', 'verbal', 'ethics', 'Prepare both sides of a debate.'),
    29: ('SA', 'verbal', 'helping_society', 'Teach a classmate a new concept.'),
    30: ('SI', 'verbal', 'helping_society', 'Interview a school counsellor about their work.'),
    31: ('AI', 'arts', 'creativity', 'Make a storyboard for a 15-second animation.'),
}


def profile(request):
    student = get_object_or_404(Student, user=request.user)
    return GuidanceProfile.objects.get_or_create(student=student)[0]


def metrics(plan):
    groups = defaultdict(list)
    for section, choices in plan.sections.items():
        for i, answer in enumerate(choices):
            item = BANK[section][i]
            if section == 'interest':
                groups[RIASEC[item[1][0]['riasec']]].append(answer * 25)
            elif section == 'values':
                groups[item[1].replace('_', ' ').capitalize()].append(answer * 25)
            elif section == 'personality':
                trait = item[1]
                reverse = i in (5, 6, 7, 9)
                if trait == 'Neuroticism':
                    trait = 'Calm under pressure'
                    reverse = not reverse
                groups[trait].append((4 - answer if reverse else answer) * 25)
            else:
                groups[LABELS[section]].append(100 if item[1][answer].get('is_correct') else 0)
    mark = Mark.objects.filter(student=plan.student).order_by('-pk').first()
    if mark and mark.raw_responses:
        answers = json.loads(mark.raw_responses)
        # Original 20 choices consistently follow these four themes.
        for pos, key in enumerate(['Analytical', 'Business', 'Creative', 'Helping'], 1):
            groups[key].append(100 * answers.count(pos) / max(len(answers), 1))
    return {key: round(mean(samples)) for key, samples in groups.items()}


def rankings(plan, scores):
    student = plan.student
    terms = set(re.findall(r'[a-z]{3,}', (student.interest_keywords or '').lower()))
    result = []
    for path in CareerPath.objects.select_related('course').order_by('pk'):
        course = path.course
        spec = PROFILES.get(int(course.course_id[3:])) if re.fullmatch('CRS[0-9]+', course.course_id) else None
        if not spec:
            continue
        codes, skill, value, project = spec
        theme = dict(R='Analytical', I='Analytical', E='Business', C='Business', A='Creative', S='Helping')[codes[0]]
        trait = dict(R='Conscientiousness', I='Openness', E='Extraversion', C='Conscientiousness', A='Openness', S='Agreeableness')[codes[0]]
        weights = {theme: 25, RIASEC[codes[0]]: 28, RIASEC[codes[1]]: 12,
                   trait: 8, value.capitalize().replace('_', ' '): 8, LABELS[skill]: 20}
        signals = [(key, scores[key], weight) for key, weight in weights.items() if key in scores]
        score = sum(val * weight for _, val, weight in signals) / (sum(weight for _, _, weight in signals) or 1)
        base_score = score
        words = set(re.findall(r'[a-z]{3,}', f'{course.name} {path.career_path_name} {path.top_job_roles}'.lower()))
        overlap = sorted(terms & words)
        if overlap:
            score += 5
        streams = course.eligible_streams or course.stream
        if 'after ug' in streams.lower() or course.degree_type.upper() == 'PG':
            continue
        fits = not student.stream_12th or student.stream_12th in streams or 'Any' in streams
        grades = student.twelfth_percentage
        if fits and student.stream_12th:
            score += 2
        if grades is not None and grades < course.min_percentage:
            score -= 3
        evidence = [f'{k} {v}/100' for k, v, _ in signals if v > 0]
        if overlap:
            evidence.append('Profile: ' + ', '.join(overlap))
        if not signals:
            continue
        result.append(dict(path=path, course=course, score=min(100, max(0, score)), project=project,
                           signals=signals, skill=LABELS[skill], overlap=overlap,
                           adjustment=round(score - base_score), base_score=round(base_score, 1),
                           role=path.top_job_roles.split(',')[0].replace('Engg', 'Engineer'), evidence=evidence,
                           warning=not fits or (grades is not None and grades < course.min_percentage)))
    return sorted(result, key=lambda row: (row['warning'], -row['score']))


def summary(plan):
    scores = metrics(plan)
    matches = rankings(plan, scores)[:3] if scores else []
    for item in matches:
        item['offers'] = CollegeCourse.listed().filter(course=item['course']).select_related('college')[:4]
    return dict(scores=scores, matches=matches, plan=plan)


def next_section(plan):
    order = ['interest', *(slug for slug in LABELS if slug != 'interest')]
    slug = next((s for s in order if plan.drafts.get(s)), None)
    slug = slug or next((s for s in order if s not in plan.sections), None)
    return dict(next_slug=slug, next_title=LABELS.get(slug), resuming=bool(plan.drafts.get(slug)))


@login_required
def centre(request):
    plan = profile(request)
    parts = [(slug, name, slug in plan.sections, len(plan.drafts.get(slug, {})))
             for slug, name in LABELS.items()]
    return render(request, 'centre.html', dict(parts=parts, plan=plan, has_report=bool(plan.sections or metrics(plan)), **next_section(plan)))


@login_required
def section(request, slug):
    if slug not in BANK:
        raise Http404
    plan = profile(request)
    draft = plan.drafts.get(slug, {})
    questions = []
    for i, item in enumerate(BANK[slug]):
        choices = SCALE if slug in ('interest', 'values', 'personality') else [a['text'] for a in item[1]]
        key = f'q{i}'
        if request.method == 'POST' and key in request.POST:
            if request.POST[key] not in [str(j) for j in range(len(choices))]:
                return HttpResponseBadRequest('Invalid choice.')
            draft[key] = int(request.POST[key])
        displayed = list(enumerate(choices))
        if choices is not SCALE:
            from random import Random
            Random(f'{plan.student_id}:{slug}:{i}').shuffle(displayed)
        questions.append((key, item[0], displayed, draft.get(key)))
    if request.method == 'POST':
        plan.drafts[slug] = draft
        if 'later' in request.POST:
            plan.save(update_fields=['drafts', 'updated_at'])
            messages.success(request, 'Progress saved. Resume from the assessment centre.')
            return redirect('centre')
        if len(draft) == len(questions):
            plan.sections[slug] = [draft[k] for k, *_ in questions]
            plan.drafts.pop(slug)
            plan.save(update_fields=['sections', 'drafts', 'updated_at'])
            return redirect('student_results')
        messages.error(request, 'Please answer every question or save and resume later.')
    return render(request, 'section.html', dict(title=LABELS[slug], questions=questions))


@login_required
def results(request):
    from .report import prepare
    plan = profile(request)
    context = prepare(summary(plan), LABELS, RIASEC)
    context.update(next_section(plan))
    return render(request, 'Stud_templates/aptitude_results.html', context)


@login_required
def suggestion(request):
    data = summary(profile(request))
    if not data['scores']:
        return JsonResponse(dict(success=False, message='Complete an assessment section first.'))
    if not data['matches']:
        return JsonResponse(dict(success=False, message=(
            'No career matches for these results yet. Try another section or browse Course finder.')))
    top = data['matches'][0]
    return JsonResponse(dict(
        success=True, course_name=top['course'].name, career_path_id=top['path'].pk,
        match_percent=round(top['score']), warning=top['warning'],
        insight=' · '.join(filter(None, [top['role'], ', '.join(top['evidence'])])),
        colleges=[dict(name=o.college.name, district=o.college.district,
                       type=o.college.college_type, rank=o.college.nirf_state_rank)
                  for o in top['offers']],
    ))


@login_required
def shortlist(request):
    plan = profile(request)
    if request.method == 'POST':
        if 'programme' in request.POST:
            try:
                pk = int(request.POST['programme'])
                if not 0 < pk < 2**63:
                    raise ValueError
            except ValueError:
                return HttpResponseBadRequest('Invalid programme.')
            if 'remove' in request.POST:
                plan.programmes = [i for i in plan.programmes if i != pk]
            elif pk not in plan.programmes:
                get_object_or_404(CollegeCourse.listed(), pk=pk)
                plan.programmes.append(pk)
            plan.save(update_fields=['programmes', 'updated_at'])
            return redirect('shortlist')
        path = get_object_or_404(CareerPath, pk=request.POST.get('path'))
        key = str(path.pk)
        if 'remove' in request.POST:
            plan.saved.pop(key, None)
        elif 'note' in request.POST:
            plan.saved[key] = request.POST['note'][:1500]
        else:
            plan.saved.setdefault(key, '')
        plan.save(update_fields=['saved', 'updated_at'])
        return redirect('shortlist')
    items = [(p, plan.saved[str(p.pk)]) for p in CareerPath.objects.filter(pk__in=plan.saved.keys()).select_related('course')]
    return render(request, 'shortlist.html', dict(items=items, programmes=CollegeCourse.listed().filter(pk__in=plan.programmes).select_related('college', 'course')))


@login_required
def assistant(request):
    return render(request, 'assistant.html', summary(profile(request)))


@require_POST
def ask(request):
    from django.http import HttpResponse
    from .chat import instructions, limited, offline_answer
    question = request.POST.get('question', '').strip()[:800]
    report = request.POST.get('report') == 'yes'
    if report and not request.user.is_authenticated:
        return JsonResponse({'error': 'Sign in for your report.'}, status=403)
    poll = request.POST.get('poll') == 'yes'
    if limited(request, poll):
        return JsonResponse({'error': 'Please wait a minute before asking again.'}, status=429)
    data = summary(profile(request)) if request.user.is_authenticated and (
        report or Student.objects.filter(user=request.user).exists()) else {'matches': []}
    if report:
        if not data['matches']:
            return HttpResponseBadRequest('Complete an assessment first.')
        question = 'Compare the suggested jobs using the scores. Give one reason per role and one next step in 60 words.'
    if not question:
        return HttpResponseBadRequest('Enter a question.')
    student = data['plan'].student if 'plan' in data else None
    matches = data['matches'][:3]
    suggestions = '; '.join(
        m['role'] + (' (check entry requirements)' if m['warning'] else '')
        + ': ' + ', '.join(m['evidence'][:3] + ([m['skill'] + ' ' + str(data['scores'][m['skill']])] if m['skill'] in data['scores'] else [])) for m in matches
    )
    from .instant import answer
    from .inference import generate
    quick = suggestions if report else answer(question, student, matches, request.POST.get('previous', ''))
    from django.conf import settings
    if not report and quick and request.POST.get('detail') != 'yes':
        return HttpResponse('Quick guide · ' + quick, content_type='text/plain; charset=utf-8')
    if report:
        system = ('Kerala career guide. Plain text under 110 words. No guarantees or invented facts. '
                  'Preferences and quizzes are exploratory. ' + (student.stream_12th or '') +
                  ' student. Suggested roles and signals: ' + (suggestions or 'No test yet.'))
    else:
        system = instructions(question, request.POST.get('page'), student, suggestions)
    history = []
    if not report:
        for previous, reply in zip(request.POST.getlist('previous')[-2:], request.POST.getlist('reply')[-2:]):
            history.extend([dict(role='user', content=previous[:220]), dict(role='assistant', content=reply[:340])])
    model = settings.REPORT_MODEL if report else settings.CHAT_MODEL
    payload = dict(model=model, stream=True, keep_alive='10m' if not report else '1m',
                   messages=[dict(role='system', content=system), *history, dict(role='user', content=question)],
                   options=dict(num_ctx=3072 if report else 2048, num_predict=180 if report else 112, temperature=0.2))
    if model.startswith('gemma4'):
        payload['think'] = False
    if not request.user.is_authenticated and not request.session.session_key:
        request.session.create()
    owner = request.user.pk if request.user.is_authenticated else request.session.session_key
    if settings.HOSTED_DEMO:
        from .cloud import explain
        if report:
            scores = ', '.join(f"{m['role']} {round(m['score'])}%" for m in matches)
            payload['messages'][0]['content'] += (
                ' Match percentages are exploratory, not probabilities. Keep scores unchanged. ' + scores)
            payload['messages'][-1]['content'] = (
                'Compare each listed profession using its exact percentage and evidence. '
                'Suggest a different small practical experiment for each. Use plain text.')
        generated = explain(payload['messages'], owner, report)
        if generated:
            text = 'AI guide · ' + generated
        else:
            fallback = ('Assessment summary · ' + suggestions if report else quick or
                        'Use Course finder to select your stream, then compare options in Colleges.')
            text = 'AI unavailable right now. ' + fallback
        return HttpResponse(text, content_type='text/plain; charset=utf-8')
    state, text = generate(payload, owner, report, request.POST.get('refresh') == 'yes', poll)
    if state in ('ready', 'cached'):
        return HttpResponse(text, content_type='text/plain; charset=utf-8')
    if state == 'pending':
        return JsonResponse({'status': state, 'summary': quick, 'partial': text}, status=202)
    if state == 'busy':
        return HttpResponse('The local model is busy. ' + (quick or 'Try a specific course name or open Course finder.'),
                            content_type='text/plain; charset=utf-8')
    return HttpResponse(offline_answer(question) if not report else 'Assessment summary · ' + suggestions,
                        content_type='text/plain; charset=utf-8')


@login_required
def forum(request):
    from .models import Discussion
    from django.core.paginator import Paginator
    topic = request.GET.get('topic')
    if request.method == 'POST':
        if 'flag' in request.POST:
            post = get_object_or_404(Discussion, pk=request.POST['flag'])
            post.flagged = True
            post.save(update_fields=['flagged'])
            messages.success(request, 'Reported for review. The post is hidden until staff review it.')
        elif 'vote' in request.POST:
            post = get_object_or_404(Discussion, pk=request.POST.get('vote'), flagged=False)
            if post.votes.filter(pk=request.user.pk).exists():
                post.votes.remove(request.user)
            else:
                post.votes.add(request.user)
        else:
            text = request.POST.get('body', '').strip()
            category = request.POST.get('category')
            parent = None
            if request.POST.get('parent'):
                parent = get_object_or_404(Discussion, pk=request.POST['parent'], parent=None, flagged=False)
                category = parent.topic
            if not text or len(text) > 1500 or category not in dict(Discussion.TOPICS):
                return HttpResponseBadRequest('Choose a category and enter up to 1500 characters.')
            Discussion.objects.create(author=request.user, topic=category, body=text, parent=parent)
        return redirect('forum')
    from django.db.models import Prefetch
    replies = Discussion.objects.filter(flagged=False).prefetch_related('votes')
    threads = Discussion.objects.filter(parent=None, flagged=False).order_by('-created').prefetch_related(
        'votes', Prefetch('replies', queryset=replies))
    if topic:
        threads = threads.filter(topic=topic)
    return render(request, 'forum.html', dict(topics=dict(Discussion.TOPICS), topic=topic,
                  threads=Paginator(threads, 15).get_page(request.GET.get('page'))))


@login_required
def reminders(request):
    from datetime import date
    from django.utils.timezone import localdate
    plan = profile(request)
    if request.method == 'POST':
        if 'remove' in request.POST:
            get_object_or_404(plan.student.deadlines, pk=request.POST['remove']).delete()
        else:
            title = request.POST.get('title', '').strip()
            try:
                due = date.fromisoformat(request.POST.get('due', ''))
            except ValueError:
                return HttpResponseBadRequest('Select a date.')
            if not title or len(title) > 120:
                return HttpResponseBadRequest('Add a title up to 120 characters.')
            plan.student.deadlines.create(title=title, due=due)
        return redirect('reminders')
    from .milestones import active_plans
    return render(request, 'reminders.html', dict(plan=plan, plans=active_plans(plan.student), today=localdate(),
                  deadlines=plan.student.deadlines.order_by('due')))
