from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from django.db import transaction, IntegrityError
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.generic import View

from core.models import College, Course, CareerPath, CollegeCourse

def landing_view(request):
    sections = 0
    if request.user.is_authenticated:
        from .models import GuidanceProfile
        answers = GuidanceProfile.objects.filter(student__user=request.user).values_list('sections', flat=True).first()
        sections = len(answers or {})
    return render(request, 'landing.html', {
        'sections': sections,
        'colleges': CollegeCourse.listed().order_by().values('college_id').distinct().count(),
        'courses': CollegeCourse.listed().order_by().values('course_id').distinct().count(),
        'careers': CareerPath.objects.count(),
    })

def register_view(request):
    if request.user.is_authenticated:
        return redirect('landing')
    
    if request.method == 'POST':
        # Read form data
        full_name = request.POST.get('full_name', '').strip()
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        
        # Validation
        errors = []
        
        if len(full_name) > 100:
            errors.append("Full name must be at most 100 characters.")
        if not full_name:
            errors.append("Full name is required.")
        if not username:
            errors.append("Username is required.")
        if len(username) < 3:
            errors.append("Username must be at least 3 characters.")
        if not email:
            errors.append("Email is required.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        
        # Check if username exists
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            errors.append("Username already taken. Choose another.")
        if User.objects.filter(email__iexact=email).exists():
            errors.append("Email already registered.")
        
        candidate = User(username=username, first_name=full_name, email=email)
        try:
            candidate.full_clean(exclude=['password', 'name'], validate_unique=False)
            validate_password(password, candidate)
        except ValidationError as exc:
            errors.extend(exc.messages)

        if errors:
            for error in errors:
                messages.error(request, error)
            return render(request, 'register.html', {
                'form_data': {'username': username, 'email': email, 'full_name': full_name}
            })
        
        # Create user
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                )
                # Set role
                user.first_name = full_name
                user.name = full_name
                user.role = 'STUDENT'
                user.save()
                
                # Create profile
                from CarrierApp.models import Student
                Student.objects.get_or_create(user=user, defaults={'full_name': full_name, 'email': email})
                
                # Auto login after registration
            login(request, user)
            messages.success(request, 
                f"Welcome to Future Pathways, {full_name}! "
                "Explore our career recommendations.")
            
            return redirect('landing')
                
        except IntegrityError:
            messages.error(request, 
                "Registration failed. Please check your details and try again.")
            return render(request, 'register.html', {
                'form_data': {'username': username, 'email': email, 'full_name': full_name}
            })
    
    return render(request, 'register.html')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('landing')
    
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        
        if not username or not password:
            messages.error(request, "Both fields are required.")
            return render(request, 'login.html')
        
        user = authenticate(request, username=username, 
                           password=password)
        
        if user is not None:
            login(request, user)
            messages.success(request, 
                f"Welcome back, {user.first_name or user.username}!")
            
            next_url = request.GET.get('next', '')
            if next_url.startswith('/') and url_has_allowed_host_and_scheme(
                    next_url, {request.get_host()}, require_https=request.is_secure()):
                return redirect(next_url)
            return redirect('landing')
        else:
            messages.error(request, 
                "Invalid username or password. Please try again.")
            return render(request, 'login.html',
                        {'username': username})
    
    return render(request, 'login.html')

@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect('landing')

def explore_view(request):
    query = request.GET.get('q', '').strip()
    course = Course.after_school().filter(course_id=request.GET.get('course', '')).first()
    from .models import GuidanceProfile
    saved = (GuidanceProfile.objects.filter(student__user=request.user)
             .values_list('programmes', flat=True).first() or []) if request.user.is_authenticated else []
    district = request.GET.get('district', '')
    
    from django.db.models import Prefetch
    offers = CollegeCourse.listed().select_related('course')
    if course:
        offers = offers.filter(course=course)
    colleges = College.objects.filter(pk__in=offers.values('college_id')).prefetch_related(
        Prefetch('college_courses', queryset=offers, to_attr='listings')).order_by('name')
    
    if query:
        colleges = colleges.filter(name__icontains=query)
    if district:
        colleges = colleges.filter(district=district)
        
    districts = College.objects.filter(pk__in=offers.values('college_id')).exclude(district__isnull=True).exclude(district='').values_list('district', flat=True).distinct().order_by('district')
    
    return render(request, 'explore.html', {
        'has_prices': offers.filter(intake_source__startswith='https://').exists(),
        'colleges': colleges,
        'districts': districts,
        'query': query, 'course': course, 'saved': saved,
        'selected_district': district
    })

def recommend_view(request):
    # The search uses only the submitted criteria and the public catalogue.
    from core.models import Course, College, CollegeCourse
    
    # Get dynamic options
    streams = Course.objects.exclude(stream='').values_list('stream', flat=True).distinct().order_by('stream')
    districts = College.objects.filter(pk__in=CollegeCourse.listed().values('college_id')).exclude(district='').exclude(district__icontains='(').values_list('district', flat=True).distinct().order_by('district')
    # Use disciplines as interest areas
    interest_areas = Course.objects.filter(pk__in=CollegeCourse.listed().values('course_id')).exclude(discipline='').values_list('discipline', flat=True).distinct().order_by('discipline')
    
    from .models import Student
    student = Student.objects.filter(user=request.user).first() if request.user.is_authenticated else None
    defaults = {'stream': student.stream_12th, 'percentage': student.twelfth_percentage,
                'district': student.district} if student else {}
    recommendations = None
    if request.method == 'POST':
        stream = request.POST.get('stream', '')
        interest = request.POST.get('interest', '')
        percentage = request.POST.get('percentage', '').strip()
        district = request.POST.get('district', '')
        courses = Course.after_school(stream) if stream in streams else Course.objects.none()
        if interest:
            courses = courses.filter(discipline__iexact=interest)
        if percentage:
            try:
                marks = float(percentage)
                if not 0 <= marks <= 100:
                    raise ValueError
                courses = courses.filter(min_percentage__lte=int(marks))
            except ValueError:
                messages.error(request, 'Enter marks from 0 to 100 or leave them blank.')
                courses = courses.none()
        offers = CollegeCourse.listed().filter(course__in=courses).select_related('college', 'course')
        if district and district != 'All Kerala':
            offers = offers.filter(college__district=district)
        recommendations = offers.order_by('-course__kerala_demand_score', 'course__name', 'college__name')

    return render(request, 'recommend.html', {
        'streams': streams,
        'districts': districts,
        'interest_areas': interest_areas,
        'recommendations': recommendations,
        'form_data': request.POST if request.method == 'POST' else defaults
    })

@login_required
def careers_view(request):
    career_paths = CareerPath.objects.all().select_related('course')
    return render(request, 'careers.html', {
        'career_paths': career_paths
    })

@login_required
def generate_roadmap_view(request, career_id):
    from core.models import CareerPath
    from core.ai_services import generate_career_roadmap
    from django.http import JsonResponse
    
    try:
        path = CareerPath.objects.get(id=career_id)
        result = generate_career_roadmap(path.career_path_name, path.course.name)
        return JsonResponse(result)
    except CareerPath.DoesNotExist:
        return JsonResponse({"error": "Career path not found."}, status=404)
    except Exception as e:
        return JsonResponse({"error": "Roadmap unavailable."}, status=500)
