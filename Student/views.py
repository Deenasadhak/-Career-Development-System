from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from CarrierApp.milestones import active_plans
from CarrierApp.models import Student, Mark, Question, Answer
from core.models import College, Course, CollegeCourse, KeralaReference, CareerPath


@login_required
def dashboard_view(request):
    from core.models import CollegeCourse, CareerPath
    from CarrierApp.models import Student, Mark
    
    try:
        student = Student.objects.get(user=request.user)
    except Student.DoesNotExist:
        student = Student.objects.create(user=request.user, full_name=request.user.first_name, email=request.user.email)
    
    completion = student.completion_percentage
    mark = Mark.objects.filter(student=student).first()
    assessment_taken = mark is not None or bool(getattr(getattr(student, 'guidance', None), 'sections', {}))
    
    # Only use details relevant to the course search.
    top_recommendations = []
    
    if student.stream_12th:
        courses = Course.after_school(student.stream_12th).filter(
            pk__in=CollegeCourse.listed().values('course_id'))
        if student.twelfth_percentage is not None:
            courses = courses.filter(min_percentage__lte=student.twelfth_percentage)
        top_recommendations = courses.order_by('-kerala_demand_score', 'name')[:3]
        
    context = {
        'student': student,
        'completion': completion,
        'sections': len(getattr(getattr(student, 'guidance', None), 'sections', {})),
        'plans': active_plans(student),
        'deadline': student.deadlines.order_by('due').first(),
        'assessment_taken': assessment_taken,
        'top_recommendations': top_recommendations,

    }
    return render(request, 'dashboard.html', context)

@login_required
def assessment_view(request):
    student = get_object_or_404(Student, user=request.user)
    mark = Mark.objects.filter(student=student).first()

    # If result already exists, show results instead of test
    if mark and request.method == 'GET' and request.GET.get('retake') != '1':
        return redirect('student_results')

    if request.method == 'POST':
        import json
        from django.http import HttpResponseBadRequest
        questions = list(Question.objects.prefetch_related('options').order_by('pk'))
        if not questions:
            return HttpResponseBadRequest("No assessment available.")
        raw_responses = []
        totals = {}
        earned = {}
        for question in questions:
            selected = request.POST.get(f'question_{question.pk}')
            options = sorted(question.options.all(), key=lambda answer: answer.pk)
            for position, option in enumerate(options, 1):
                if str(option.pk) == selected:
                    raw_responses.append(position)
                    break
            else:
                return HttpResponseBadRequest("Choose one valid answer for each question.")
            key = question.category
            totals[key] = totals.get(key, 0) + question.marks
            earned[key] = earned.get(key, 0) + (question.marks if option.is_correct else 0)

        total_marks = sum(earned.values())
        dimensions = {key: round(100 * earned[key] / value)
                      for key, value in totals.items() if value}
        report = ("These percentages show how your choices match the questionnaire key. "
                  "They do not measure ability or predict success. Use them to start a "
                  "conversation with a career counsellor.")

        if mark:
            mark.mark = total_marks
            mark.ai_report = report
            mark.dimensions_json = json.dumps(dimensions)
            mark.raw_responses = json.dumps(raw_responses)
            mark.save()
        else:
            Mark.objects.create(
                student=student, 
                mark=total_marks, 
                ai_report=report, 
                dimensions_json=json.dumps(dimensions),
                raw_responses=json.dumps(raw_responses)
            )
        
        messages.success(request, f"Assessment submitted! Your results are ready.")
        return redirect('student_results')

    questions = Question.objects.order_by("pk")
    answers = Answer.objects.order_by("pk")
    
    return render(request, 'Stud_templates/aptitude_test.html', {
        'questions': questions,
        'answers': answers,
        'mark': mark,
        'student': student
    })

@login_required
def retake_assessment_view(request):
    student = get_object_or_404(Student, user=request.user)
    from django.urls import reverse
    return redirect(reverse('student_assessment') + '?retake=1')

@login_required
def edit_profile_view(request):
    from CarrierApp.forms import StudentProfileForm
    student = get_object_or_404(Student, user=request.user)
    
    if request.method == 'POST':
        form = StudentProfileForm(request.POST, instance=student)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('student_dashboard')
        else:
            messages.error(request, "Please correct the errors in the form.")
    else:
        form = StudentProfileForm(instance=student)
    
    return render(request, 'edit_profile.html', {'form': form, 'student': student})

@login_required
def profile_view(request):
    return redirect('edit_profile')


@login_required
def course_guidance_view(request):
    district = request.GET.get('district') or Student.objects.filter(user=request.user).values_list('district', flat=True).first()
    references = KeralaReference.objects.order_by('district')
    return render(request, 'guidance.html', {
        'districts': references, 'reference': references.filter(district=district).first(),
        'courses': Course.after_school().filter(cap_applicable=True).order_by('name'),
    })


@login_required
def college_discovery_view(request):
    return redirect('explore')


@login_required
def career_guidance_view(request):
    return redirect('assistant')
