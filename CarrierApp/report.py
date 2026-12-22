"""Presentation and exploration plans for the assessment report."""
from django.utils import timezone

# Starter catalogue: focus, review task, final outcome.
PRACTICE = {
    1: ('Python, debugging and version control', 'Write five tests, including two invalid inputs. Ask a classmate to try the app.', 'Publish the source, test results and a short demo of one bug you fixed.'),
    2: ('circuit diagrams and digital logic', 'Document three state transitions and check the simulation against them.', 'Present the annotated circuit diagram and a recording of the simulation.'),
    3: ('scale drawing and estimating', 'Compare two layouts for material cost and accessibility.', 'Present a scaled plan with a cost sheet and assumptions.'),
    5: ('energy units and data analysis', 'Check a week of estimated consumption against an example bill.', 'Present a chart of usage and two ways to reduce waste.'),
    7: ('semantic HTML, CSS and JavaScript', 'Add a keyboard-friendly project filter and test the page on a phone.', 'Deploy the portfolio and record two improvements from user feedback.'),
    9: ('human biology and communication', 'Compare two training routes using current official course descriptions.', 'Write a reflection on the training commitment and questions for a mentor.'),
    11: ('chemistry fundamentals and numerical accuracy', 'Make a mock stock register with fictional items. Check dates, units and duplicate entries.', 'Show a mentor the register and a checklist for catching recording errors.'),
    13: ('patient communication and teamwork', 'Compare supervised placement requirements at two institutions.', 'Summarise the placements and reflect on working in teams.'),
    14: ('soil science and observation', 'Compare the growth records and costs from two planting conditions.', 'Present a garden log with a chart and budget.'),
    15: ('marine ecology and field notes', 'Compare two local conservation strategies using public reports.', 'Prepare a one-page habitat case study.'),
    16: ('perspective drawing and spatial reasoning', 'Create two layouts and ask classmates to compare accessibility.', 'Build a design portfolio page showing the revised floor plan.'),
    20: ('spreadsheets and accounting principles', 'Check a sample budget against three unexpected expenses.', 'Present a budget dashboard with a written explanation of variances.'),
    21: ('market research and communication', 'Interview three potential users and revise the value proposition.', 'Deliver a three-minute pitch with a simple cost forecast.'),
    22: ('bookkeeping and reconciliation', 'Locate deliberate discrepancies in a sample cash book.', 'Create an audit trail with corrected entries and explanations.'),
    24: ('statistics and economic reasoning', 'Compare trends in two regions and document limitations.', 'Write a brief with two charts and a source list.'),
    25: ('reporting and editing', 'Fact-check each claim and edit for two audiences.', 'Publish two writing samples and a short editorial reflection.'),
    27: ('research and argument structure', 'Ask a peer to challenge your evidence and revise one claim.', 'Record a short oral argument and prepare a source index.'),
    29: ('lesson planning and explanation', 'Use three questions to check what your learner understood.', 'Create a revised lesson plan with a feedback summary.'),
    30: ('active listening and research literacy', 'Compare counselling and HR training routes with a mentor.', 'Prepare a career comparison and a reflective learning journal.'),
    31: ('visual storytelling and timing', 'Create a rough cut and gather feedback on pacing.', 'Export a short animation and show the storyboard alongside it.'),
}


def enrich(item, student):
    course = item['course']
    focus, review, outcome = PRACTICE[int(course.course_id[3:])]
    signals = item['signals']
    best = sorted(signals, key=lambda s: -s[1])
    item['highlights'] = best[:2]
    skill = item['skill']
    level = dict((k, v) for k, v, _ in signals).get(skill)
    if level is None:
        study = f'Complete the {skill} section to establish your starting point.'
    elif level >= 80:
        study = f'Your {skill} score is {level}/100. Start with a practical challenge and document your decisions.'
    else:
        study = f'Your {skill} score is {level}/100. Begin with two guided practice sessions each week and review mistakes.'
    district = student.district
    nearby = next((o.college.name for o in item['offers'] if o.college.district == district), None)
    if item['warning']:
        verify = 'Check stream and marks requirements with the institution before committing to this route.'
    elif nearby:
        verify = f'Ask {nearby} in {district} about its current entry requirements and placement opportunities.'
    else:
        verify = f'Check current requirements for {course.name} and compare two institutions.'
    item['roadmap'] = [
        ('Days 1–14', 'Build your foundation', f'Focus on {focus}. {study}'),
        ('Days 15–30', 'Try the work', item['project'] + ' Keep a weekly log of what you enjoyed and what felt difficult.'),
        ('Days 31–60', 'Test and refine', review),
        ('Days 61–90', 'Review your decision', outcome + ' ' + verify),
    ]
    item['stages'] = [
        [f'Practise {focus}.', study],
        [item['project'], 'Keep a weekly log of what you enjoyed and what felt difficult.'],
        [review, 'Record two improvements and try one of them.'],
        [outcome, verify],
    ]
    item['percent'] = round(item['score'])
    item['coverage'] = len(signals)
    item['adjustment'] = f"{item['adjustment']:+d}"


def prepare(data, labels, interests):
    student = data['plan'].student
    scores = data['scores']
    groups = [('Skill tests', list(labels.values())[:5]), ('Career interests', list(interests.values())),
              ('Work style', ['Openness', 'Conscientiousness', 'Extraversion', 'Agreeableness', 'Calm under pressure']),
              ('Quick quiz', ['Analytical', 'Business', 'Creative', 'Helping'])]
    used = {key for _, keys in groups for key in keys}
    groups.append(('Work values', [key for key in scores if key not in used]))
    data['charts'] = [(name, sorted([(key, scores[key]) for key in keys if key in scores],
                                   key=lambda row: -row[1])) for name, keys in groups if any(k in scores for k in keys)]
    from .milestones import tracker
    active = {row.path_id: row for row in student.roadmaps.all()}
    for item in data['matches']:
        enrich(item, student)
        item['tracker'] = tracker(item['path'].pk, item['stages'], active.get(item['path'].pk))
    data['student'] = student
    data['today'] = timezone.localdate()
    return data
