"""Bounded local context for student questions. No contact details or saved notes."""
import re

from django.core.cache import cache
from django.db.models import Q

from core.models import College, CollegeCourse, Course


def limited(request, poll=False):
    identity = (f'user-{request.user.pk}' if request.user.is_authenticated
                else 'guest-' + request.META.get('REMOTE_ADDR', 'unknown'))
    key = ('poll:' if poll else 'chat-limit:') + identity
    if cache.add(key, 1, 60):
        return False
    try:
        return cache.incr(key) > (80 if poll else 12 if request.user.is_authenticated else 4)
    except ValueError:
        return False


def words(text):
    text = re.sub(r'(?<=\w)\.(?=\w)', '', text.casefold())
    return set(re.findall(r'[a-z0-9]{2,}', text)) - {
        'the', 'and', 'for', 'college', 'colleges', 'universities', 'university',
        'courses', 'course', 'in', 'to', 'of', 'is', 'can', 'me', 'which', 'what',
        'my', 'do', 'after', 'how', 'kerala', 'at', 'or', 'on', 'an', 'are'}


def catalogue(question):
    tokens = words(question)
    if 'cse' in tokens:
        tokens.update(['btech', 'computer', 'science'])
    for name, alias in [('kochi', 'ernakulam'), ('trivandrum','thiruvananthapuram'), ('calicut','kozhikode')]:
        if name in tokens:
            tokens.add(alias)
    if not tokens:
        return ''
    from .models import Student
    districts = [d for d, _ in Student.DISTRICT_CHOICES]
    district = next((d for d in districts if d and d.casefold() in tokens), None)
    ranked = []
    for course in Course.after_school().only('name', 'discipline', 'eligible_streams', 'min_percentage', 'top_job_roles'):
        score = (5 * len(tokens & words(course.name)) + 2 * len(tokens & words(course.discipline))
                 + len(tokens & words(course.top_job_roles)))
        if score:
            ranked.append((score, course))
    ranked.sort(key=lambda pair: -pair[0])
    exact = [pair for pair in ranked if words(pair[1].name.split('(')[0]) and
             words(pair[1].name.split('(')[0]).issubset(tokens)]
    if exact:
        ranked = exact
    courses = [c for score, c in ranked[:3] if score >= ranked[0][0] / 2]
    lines = [f'{c.name} — possible roles include {c.top_job_roles[:85]}'
             for c in courses]
    offers = CollegeCourse.listed().select_related('college', 'course')
    if district:
        offers = offers.filter(college__district=district)
    if courses:
        offers = offers.filter(course__in=courses)
    # Narrow named college questions using distinctive words in the catalogue.
    if 'college' in question.lower() or 'university' in question.lower() or not courses:
        named = Q()
        for term in sorted(tokens, key=len, reverse=True)[:6]:
            if len(term) >= 5 and term != (district or '').casefold() and term not in {
                    'science', 'engineering', 'technology', 'management', 'commerce', 'computer'}:
                named |= Q(college__name__icontains=term)
        if named and offers.filter(named).exists():
            offers = offers.filter(named)
        elif not (courses or district):
            return ''
    found = list(offers[:5])
    if not found and district:
        lines.append(f'No matching listing for {district} in this catalogue. Other options may exist.')
    for item in found:
        lines.append(f'{item.course.name} at {item.college.name}, {item.college.district}, '
                     f'({item.reviewed_on or "unverified example"})')
    return '\n'.join(lines)[:1500]


def instructions(question, page, student, suggestions):
    screens = {
        'landing': 'After Class 12 guide', 'recommend': 'Course finder',
        'explore': 'College directory', 'centre': 'Assessment centre',
        'roadmaps': 'My roadmaps', 'student_results': 'Career report',
        'reminders': 'Reminders', 'student_dashboard': 'Dashboard',
        'edit_profile': 'Profile', 'course_guidance': 'Admission guide',
        'section': 'Assessment in progress. Explain concepts without supplying test answers.',
    }
    context = f"""Kerala Class 12 adviser. Answer in the student's language in 45 words or fewer.
Give a practical next step. Do not request personal data, answer assessment questions or invent fees,
dates, colleges or eligibility. Verify admissions in the official prospectus. Scores are exploratory.
Current screen: {screens.get(page, 'Student guidance')}."""
    if re.search(r'page|where|how do i use|navigate|dashboard', question, re.I):
        context += ' Guide, Course finder, Colleges and Assessment are tabs. More has reports, saved paths, roadmaps and reminders.'
    if student:
        if not re.search(r'my |match|suit|assessment|result|score', question, re.I):
            suggestions = ''
        context += f"\nStream: {student.stream_12th or 'unknown'}. Career signals: {suggestions or 'None yet'}."
        if re.search(r'roadmap|task|milestone|overdue|progress', question, re.I):
            from .milestones import active_plans
            for plan in active_plans(student)[:3]:
                step = plan['next_step']
                context += f"\n{plan['role']}: {plan['count']}/8 tasks completed."
                if step:
                    context += f" Next: {step['title']} due {step['due']}."
    facts = catalogue(question)
    return context + ('\nProgramme examples only:\n' + facts[:680] if facts else '')


def offline_answer(question):
    facts = catalogue(question)
    if facts:
        return ('AI is offline. Historical catalogue matches\n\n' + facts +
                '\n\nCheck current fees and eligibility with the institution.')
    return ('AI is offline. Start with Assessment to explore your strengths, then use Course finder '
            'to match your stream. Open Colleges to filter by course and district, and select '
            'two or three colleges to compare. For current deadlines check the official prospectus.')
