from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Login, Student, Answer, Question, Mark


@admin.register(Login)
class AccountAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'is_active', 'is_staff')
    list_filter = ('role', 'is_active', 'is_staff')
    fieldsets = UserAdmin.fieldsets + (
        ('Account details', {'fields': ('role', 'phone', 'login_method',
                                         'is_email_verified', 'is_phone_verified')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Account details', {'fields': ('email', 'role')}),
    )


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'district', 'stream_12th', 'twelfth_percentage')
    list_filter = ('stream_12th', 'district')
    search_fields = ('full_name', 'email', 'user__username')
    autocomplete_fields = ('user',)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('question', 'category', 'marks')
    search_fields = ('question', 'category')


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('answer', 'question', 'is_correct')
    list_filter = ('is_correct',)
    search_fields = ('question__question', 'answer')
    autocomplete_fields = ('question',)


@admin.register(Mark)
class ResultAdmin(admin.ModelAdmin):
    list_display = ('student', 'mark', 'created_at')
    search_fields = ('student__full_name', 'student__user__username')
    autocomplete_fields = ('student',)


from .models import Discussion


@admin.register(Discussion)
class DiscussionAdmin(admin.ModelAdmin):
    list_display = ('body', 'topic', 'author', 'created', 'verified', 'flagged')
    list_filter = ('flagged', 'topic', 'verified')
    readonly_fields = ('author', 'body', 'parent', 'topic', 'votes')
    search_fields = ('body',)

    def has_add_permission(self, request):
        return False
