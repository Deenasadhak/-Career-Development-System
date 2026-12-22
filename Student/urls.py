from django.urls import path
from Student import views
from CarrierApp import guidance, milestones, notifications
from django.views.generic import TemplateView

urlpatterns = [
    path('reminders/preferences/', notifications.preferences, name='reminder_preferences'),
    path('reminders/device/', notifications.device, name='push_device'),
    path('reminders/worker.js', TemplateView.as_view(template_name='push-worker.js',
                                                   content_type='application/javascript'), name='push_worker'),
    path('roadmaps/', milestones.roadmaps, name='roadmaps'),
    path('roadmaps/<int:path_id>/update/', milestones.update, name='roadmap_update'),
    path('roadmaps/<int:path_id>/calendar/', milestones.calendar, name='roadmap_calendar'),
    path('forum/', guidance.forum, name='forum'),
    path('reminders/', guidance.reminders, name='reminders'),
    path('assessments/', guidance.centre, name='centre'),
    path('assessments/<slug:slug>/', guidance.section, name='section'),
    path('assistant/', guidance.assistant, name='assistant'),
    path('assistant/ask/', guidance.ask, name='ask'),
    path('saved/', guidance.shortlist, name='shortlist'),
    path('dashboard/', views.dashboard_view, name='student_dashboard'),
    path('profile/', views.profile_view, name='student_profile'),
    path('profile/edit/', views.edit_profile_view, name='edit_profile'),
    path('assessment/', views.assessment_view, name='student_assessment'),
    path('results/', guidance.results, name='student_results'),
    path('course-guidance/', views.course_guidance_view, name='course_guidance'),
    path('college-discovery/', views.college_discovery_view, name='college_discovery'),
    path('career-guidance/', views.career_guidance_view, name='career_guidance'),
    path('assessment/retake/', views.retake_assessment_view, name='retake_assessment'),
    path('explore-career-ajax/', guidance.suggestion, name='explore_career_ajax'),
]
