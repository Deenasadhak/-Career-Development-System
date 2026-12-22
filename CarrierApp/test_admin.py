from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from .models import Login


class AdminDesignTests(TestCase):
    def test_staff_with_view_only_access(self):
        staff = Login.objects.create_user("reader", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_college"))
        self.client.force_login(staff)
        page = self.client.get(reverse("admin:index"), secure=True)
        self.assertContains(page, reverse("admin:core_college_changelist"))
        self.assertNotContains(page, reverse("admin:core_college_add"))
        self.assertNotContains(page, reverse("admin:CarrierApp_student_changelist"))
        self.assertEqual(self.client.get(reverse("admin:core_college_add"), secure=True).status_code, 403)

    def test_shared_branding(self):
        staff = Login.objects.create_superuser("manager", password="test-only")
        self.client.force_login(staff)
        for name in ("index", "password_change", "core_course_add",
                     "CarrierApp_student_changelist", "auth_group_add"):
            response = self.client.get(reverse("admin:" + name), secure=True)
            self.assertContains(response, "path-admin.css")
            self.assertContains(response, "Future Pathways")
