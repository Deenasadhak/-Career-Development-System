from django.urls import path
from . import views, operations
from django.contrib.auth import views as auth

urlpatterns = [
    path('live/', operations.live, name='live'),
    path('health/', operations.health, name='health'),
    path('privacy/', operations.privacy, name='privacy'),
    path('privacy/export/', operations.export, name='export_data'),
    path('recover/', auth.PasswordResetView.as_view(template_name='recover.html',
         email_template_name='recover_email.txt', subject_template_name='recover_subject.txt'), name='password_reset'),
    path('recover/sent/', auth.PasswordResetDoneView.as_view(template_name='recover.html'), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth.PasswordResetConfirmView.as_view(template_name='recover.html'), name='password_reset_confirm'),
    path('reset/complete/', auth.PasswordResetCompleteView.as_view(template_name='recover.html'), name='password_reset_complete'),
    path('', views.landing_view, name='landing'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('explore/', views.explore_view, name='explore'),
    path('recommend/', views.recommend_view, name='recommend'),
    path('careers/', views.careers_view, name='careers'),
    path('generate-roadmap/<int:career_id>/', views.generate_roadmap_view, name='generate_roadmap'),
]



