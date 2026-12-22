"""Local retrieval for common intents, student progress and programme searches."""
import math
import re
from collections import Counter
from functools import lru_cache

from .chat import catalogue
from .milestones import active_plans

GUIDES = [
    ('after 12th class 12 confused undecided start options future choose path subjects study',
     'Start with two activities you enjoy. Try the interests section in Assessment. Then enter just your stream in Course finder and compare the subjects in two degrees. Which school subject did you enjoy most?'),
    ('scholarship scholarships grants financial aid funding afford education loan',
     'Check your institution’s scholarships page and the official scholarship portal for eligibility, income limits and closing dates. Prepare your marksheet and the certificates each scheme requests. Never send identity numbers or bank details in chat.'),
    ('fees tuition budget costs hostel affordable cost cheap price',
     'Compare tuition, compulsory charges, travel and accommodation for the full degree. Ask the college for its current written fee schedule. Unverified historical prices are hidden.'),
    ('admissions admission apply application process entrance eligibility documents deadline last date allotment cap',
     'Open Admission guide and check the official prospectus for your admission year. Confirm subjects and entrance tests, prepare your documents and save the application receipt. Add a reminder for each deadline.'),
    ('compare colleges best college university campus location distance',
     'In Colleges, filter by programme and district. Tick two or three colleges and select Compare. Check each programme source, then compare the syllabus, travel and total cost. Rankings alone cannot tell you which college fits.'),
    ('assessment test quiz sections save retake results report scores aptitude',
     'Open Assessment and choose a section. Each has 15 questions. You can save a draft and resume later. Your report updates after each completed section. Scores describe your answers and do not predict admission.'),
    ('reminders reminder notification notifications push email overdue alerts',
     'Open Reminders, then Email & push preferences. Choose a time and how often to follow up. Push needs permission on each device. Completing a milestone stops its reminders.'),
    ('stream course finder marks percentage result pending interests',
     'Choose Science, Commerce or Arts in Course finder. Leave marks blank if results are pending. Start with All interests and narrow by district later. Check subject requirements in the official prospectus.'),
    ('skills practise prepare portfolio internship experience improve',
     'Pick one role. Read three job descriptions and list one skill they share. Spend a week building a small example, ask for feedback and add it to a portfolio. Which role are you considering?'),
    ('password reset forgot recover account login sign in',
     'Choose Forgot password on the sign-in page and enter your account email. Use the newest reset link. Never share your password or reset link in chat.'),
    ('കരിയർ പഠനം പ്ലസ് ടു ശേഷം കോഴ്സ് കോളേജ് തിരഞ്ഞെടുക്കാം',
     'ആദ്യം നിങ്ങൾക്ക് ഇഷ്ടമുള്ള രണ്ട് വിഷയങ്ങൾ കണ്ടെത്തൂ. Assessment വഴി താൽപര്യങ്ങൾ പരിശോധിക്കാം. Course finder ൽ നിങ്ങളുടെ സ്ട്രീം നൽകി കോഴ്സുകൾ നോക്കൂ. Colleges ൽ ജില്ല തിരഞ്ഞെടുത്ത് കോളേജുകൾ താരതമ്യം ചെയ്യാം.'),
]


def features(text):
    result = Counter()
    for word in re.findall(r'[a-z0-9]+|[\u0d00-\u0d7f]+', text.casefold()):
        if len(word) < 3 or word in {'the', 'and', 'for', 'with', 'what', 'how', 'can', 'which', 'are', 'you'}:
            continue
        result[word] += 3
        for i in range(len(word)-2):
            result['#'+word[i:i+3]] += 1
    return result


@lru_cache(maxsize=1)
def index():
    docs = [features(title) for title, _ in GUIDES]
    counts = Counter(token for doc in docs for token in doc)
    idf = {t: 1 + math.log((1+len(docs))/(1+n)) for t, n in counts.items()}
    return idf, [vector(doc, idf) for doc in docs]


def vector(doc, idf):
    weighted = {t: count * idf[t] for t, count in doc.items() if t in idf}
    norm = math.sqrt(sum(x*x for x in weighted.values())) or 1
    return {t: x/norm for t, x in weighted.items()}


def retrieve(question):
    idf, docs = index()
    query = vector(features(question), idf)
    score, i = max((sum(weight * doc.get(t, 0) for t, weight in query.items()), i)
                   for i, doc in enumerate(docs))
    return GUIDES[i][1] if score >= .19 else ''


def answer(question, student, matches, previous=''):
    q = question.casefold()
    if re.search(r'roadmap|milestone|task|progress', q):
        plans = active_plans(student) if student else []
        if not plans:
            return 'Open your career report and start a roadmap. It has eight tasks across four milestones. Tick each task to save your progress.'
        rows = []
        for plan in plans[:3]:
            step = plan['next_step']
            note = 'Complete'
            if step:
                task = next(t for _, t, done in step['tasks'] if not done)
                note = f"{step['title']} by {step['due']:%d %b %Y} — {task}"
            rows.append(f"{plan['role']} · {plan['count']}/8 tasks. {note}")
        return '\n\n'.join(rows)
    if re.search(r'suits? me|career match|my results|my strengths|my report|best career|profession', q):
        if not matches:
            return 'Start with Career interests under Assessment. Complete a skills section next, then open Career report to see the evidence behind your matches.'
        return '\n'.join(f"{m['role']} — {', '.join(m['evidence'][:2])}" for m in matches) + (
            '\n\nTry a small project in each role before choosing. These signals are exploratory.')
    if re.search(r'[\u0d00-\u0d7f]', q):
        return retrieve(q) or 'ഏത് കോഴ്സിനെക്കുറിച്ചാണ് അറിയേണ്ടത്? കോഴ്സിന്റെ പേരും ജില്ലയും പറയാമോ?'
    if re.search(r'\b(hi|hello|hey)\b', q) and len(q) < 15:
        return 'Hi! What stream did you study, and what are you curious about? You can also ask about a course or district.'
    if re.search(r'\b(science|commerce|arts|humanities)\b', q) and not re.search(r'computer|bca|bsc|btech|bba|bcom|college', q):
        examples = ('B.Com, BBA and BCA' if 'commerce' in q else
                    'B.Sc Computer Science, engineering and BCA' if 'science' in q else
                    'BA English, economics and BBA')
        return f'Explore {examples}. Compare the first-year syllabus and the kinds of projects you would complete. Check subject requirements with each institution. Which activity interests you most?'
    if re.search(r'coding|programming|software|developer', q) and not re.search(r'college|degree options|fees|bca|btech', q):
        return ('Try building a small study planner. Start with a task list, then add deadlines and a filter. '
                'If you enjoy debugging, compare BCA, B.Sc Computer Science and B.Tech Computer Science. '
                'Check their subject requirements before applying.')
    if re.search(r'after 12|class 12|start after|no idea|confused|what can i study', q) and not re.search(r'college|bca|commerce|science|arts|mba|engineering|medical', q):
        return GUIDES[0][1]
    if previous and re.search(r'\b(it|those|there|them|these|its|fees|cost|district)\b', q):
        question = question + ' ' + previous[:120]
    if re.search(r'fee|price|tuition|cost|budget', q):
        return GUIDES[2][1] + ('\n\n' + catalogue(question) if previous or 'college' in q else '')
    facts = catalogue(question)
    if facts:
        note = 'Check the programme source in Colleges for current fees and entry requirements.'
        return facts + '\n\n' + note
    return retrieve(q)

