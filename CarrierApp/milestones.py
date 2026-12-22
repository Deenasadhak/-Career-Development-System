from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import RoadmapProgress, Student

MILESTONES = (
    (14, 'Build your foundation'), (30, 'Try the work'),
    (60, 'Test and refine'), (90, 'Review your decision'),
)


def today():
    return timezone.localdate(timezone=ZoneInfo('Asia/Kolkata'))


def tracker(path_id, stages, record=None):
    start = record.started if record else None
    completed = set(record.completed) if record else set()
    tasks = record.stages if record else stages
    current = today()
    rows = []
    reminders = []
    previous = 0
    for index, (end, title) in enumerate(MILESTONES):
        pairs = [(n, text, n in completed)
                 for n, text in enumerate(tasks[index], start=index * 2)]
        done = all(checked for _, _, checked in pairs)
        due = start + timedelta(days=end - 1) if start else None
        status = ''
        if done:
            status = 'Complete'
        elif due:
            delta = (due - current).days
            if delta < 0:
                status = 'Overdue'
            elif delta == 0:
                status = 'Due today'
            elif delta == 1:
                status = 'Due tomorrow'
            elif delta <= 7:
                status = f'Due in {delta} days'
        row = dict(title=title, tasks=pairs, due=due, status=status, done=done,
                   days=f'Days {previous + 1}–{end}', index=index + 1)
        rows.append(row)
        if status and not done:
            reminders.append(row)
        previous = end
    return dict(path_id=path_id, started=start, today=current, rows=rows,
                count=len(completed), percent=round(100 * len(completed) / 8),
                reminders=reminders, next_step=next((r for r in rows if not r['done']), None))


def active_plans(student):
    plans = []
    for row in student.roadmaps.select_related('path').order_by('started'):
        data = tracker(row.path_id, row.stages, row)
        data['role'] = row.path.top_job_roles.split(',')[0].replace('Engg', 'Engineer')
        plans.append(data)
    return sorted(plans, key=lambda item: item['next_step']['due'] if item['next_step'] else date.max)


@login_required
@require_POST
def update(request, path_id):
    from .guidance import profile, summary
    from .report import enrich
    student = get_object_or_404(Student, user=request.user)
    with transaction.atomic():
        record = student.roadmaps.select_for_update().filter(path_id=path_id).first()
        if not record:
            item = next((item for item in summary(profile(request))['matches']
                         if item['path'].pk == path_id), None)
            if not item:
                raise Http404
            try:
                start = date.fromisoformat(request.POST.get('start', today().isoformat()))
                start + timedelta(days=90)
            except (ValueError, OverflowError):
                return HttpResponseBadRequest('Choose a valid start date.')
            enrich(item, student)
            record, _ = RoadmapProgress.objects.get_or_create(
                student=student, path_id=path_id, defaults=dict(started=start, stages=item['stages']))
        if 'task' in request.POST:
            key = request.POST['task']
            if key not in {str(i) for i in range(8)} or request.POST.get('done') not in ('0', '1'):
                transaction.set_rollback(True)
                return HttpResponseBadRequest('Invalid task.')
            completed = set(record.completed)
            if request.POST['done'] == '1':
                completed.add(int(key))
            else:
                completed.discard(int(key))
            record.completed = sorted(completed)
            record.save(update_fields=['completed'])
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return render(request, 'tracker.html', {'track': tracker(path_id, record.stages, record)})
    return redirect('roadmaps')


@login_required
def roadmaps(request):
    student = get_object_or_404(Student, user=request.user)
    return render(request, 'roadmaps.html', {'plans': active_plans(student)})


@login_required
def calendar(request, path_id):
    row = get_object_or_404(RoadmapProgress, student__user=request.user, path_id=path_id)
    stamp = timezone.now().strftime('%Y%m%dT%H%M%SZ')
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Future Pathways//Milestones//EN']
    role = row.path.top_job_roles.split(',')[0].replace('Engg', 'Engineer')
    role = ''.join(c for c in role if c.isalnum() or c in ' -')[:26]
    for stage in tracker(path_id, row.stages, row)['rows']:
        if stage['done'] or stage['due'] < today():
            continue
        due = stage['due']
        lines.extend(['BEGIN:VEVENT', f"UID:fp-{row.pk}-{stage['index']}@futurepathways.local",
                      'DTSTAMP:' + stamp, 'DTSTART;VALUE=DATE:' + due.strftime('%Y%m%d'),
                      'DTEND;VALUE=DATE:' + (due + timedelta(days=1)).strftime('%Y%m%d'),
                      f"SUMMARY:{role} - {stage['title']}", 'BEGIN:VALARM', 'ACTION:DISPLAY',
                      'TRIGGER:-P7D', 'DESCRIPTION:Career milestone due in one week',
                      'END:VALARM', 'END:VEVENT'])
    lines.append('END:VCALENDAR')
    response = HttpResponse('\r\n'.join(lines) + '\r\n', content_type='text/calendar; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="roadmap-{path_id}.ics"'
    return response
