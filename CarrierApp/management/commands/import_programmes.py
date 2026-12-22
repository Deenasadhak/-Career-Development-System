"""Import only course availability, without inventing costs, grades or seats."""
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import College, CollegeCourse, Course

KEAM = 'https://cee.kerala.gov.in/keam2026/pdf/Prospectus.pdf#page='
MGU = 'https://cap.mgu.ac.in/collegeinfo/collegeprofile.jsp?degree=ug&token='
CHECKED = date(2026, 12, 22)
# College identifier, display name, district, course identifiers, official source.
ROWS = [
    ('COL001', 'College of Engineering Trivandrum (CET)', 'Thiruvananthapuram', [1,2,3,4], KEAM+'105'),
    ('COL002', 'Government Engineering College Thrissur (GEC)', 'Thrissur', [1,2,3,4], KEAM+'105'),
    ('COL003', 'Model Engineering College', 'Ernakulam', [1,2,4], KEAM+'106'),
    ('COL005', 'Government Engineering College Barton Hill', 'Thiruvananthapuram', [2,3,4,6], KEAM+'105'),
    ('COL006', 'TKM College of Engineering', 'Kollam', [1,2,3,4], KEAM+'105'),
    ('KEAM-KTE', 'Rajiv Gandhi Institute of Technology, Pampady', 'Kottayam', [1,2,3,4], KEAM+'105'),
    ('KEAM-PKD', 'Government Engineering College, Sreekrishnapuram', 'Palakkad', [1,2,3,4,6], KEAM+'105'),
    ('KEAM-WYD', 'Government Engineering College, Mananthavady', 'Wayanad', [1,2,4], KEAM+'105'),
    ('KEAM-IDK', 'Government Engineering College, Painavu', 'Idukki', [1,2,4,6], KEAM+'105'),
    ('KEAM-KNR', 'Government College of Engineering, Kannur', 'Kannur', [1,2,3,4], KEAM+'105'),
    ('KEAM-ADR', 'College of Engineering, Adoor', 'Pathanamthitta', [1,2,4], KEAM+'106'),
    ('KEAM-CEC', 'College of Engineering, Cherthala', 'Alappuzha', [1,2], KEAM+'106'),
    ('MGU-82', 'Swamy Saswathikananda College, Poothotta', 'Ernakulam', [7,8,20,21,25], MGU+'ODI%3D'),
    ('MGU-127', 'Mar Gregorios Abdul Jaleel Arts & Science College, North Paravoor', 'Ernakulam', [7,20,21,30], MGU+'MTI3'),
    ('MGU-145', 'School of Technology and Applied Sciences, Edappally', 'Ernakulam', [7,8], MGU+'MTQ1'),
]

for district, code in [
    ('Thiruvananthapuram','COL021'), ('Kozhikode','COL022'), ('Ernakulam','KEAM-CMC'),
    ('Kollam','KEAM-KLM'), ('Kannur','KEAM-KNM'), ('Kottayam','KEAM-KTM'),
    ('Malappuram','KEAM-MLP'), ('Palakkad','KEAM-PKM'), ('Thrissur','KEAM-TCM'),
    ('Idukki','KEAM-IDM'), ('Pathanamthitta','KEAM-PTM'), ('Kasaragod','KEAM-KSM'),
    ('Wayanad','KEAM-WYM'), ('Alappuzha','KEAM-ALP')]:
    town = {'Kollam':'Parippally, Kollam','Kannur':'Pariyaram, Kannur',
            'Malappuram':'Manjeri, Malappuram','Pathanamthitta':'Konni, Pathanamthitta'}.get(district, district)
    name = 'Government TD Medical College Alappuzha' if code == 'KEAM-ALP' else 'Government Medical College ' + town
    ROWS.append((code, name, district, [9], KEAM+'123'))
for district, code in [('Alappuzha','KEAM-ALD'), ('Kozhikode','KEAM-KKD'),
                       ('Kannur','KEAM-KND'), ('Kottayam','KEAM-KTD'),
                       ('Thrissur','KEAM-TCD'), ('Thiruvananthapuram','COL025')]:
    ROWS.append((code, 'Government Dental College ' + district, district, [10], KEAM+'124'))


class Command(BaseCommand):
    help = 'Link reviewed programme families to their original source after loading the catalogue.'

    @transaction.atomic
    def handle(self, **options):
        count = 0
        for code, name, district, courses, source in ROWS:
            college, _ = College.objects.get_or_create(college_id=code, defaults={
                'name': name, 'district': district, 'university': 'Mahatma Gandhi University'
                if source.startswith(MGU) else 'Kerala University of Health Sciences' if courses in ([9], [10])
                else 'APJ Abdul Kalam Technological University'})
            if college.name != name or college.district != district:
                raise CommandError(f'Review conflicting college record {code}')
            for number in courses:
                course = Course.objects.get(course_id=f'CRS{number:03}')
                row, _ = CollegeCourse.objects.get_or_create(college=college, course=course,
                                                             defaults={'academic_year': '2026'})
                if row.reviewed_on and row.reviewed_on >= CHECKED:
                    continue
                row.programme_source, row.reviewed_on = source, CHECKED
                row.save(update_fields=['programme_source', 'reviewed_on'])
                count += 1
        self.stdout.write(f'Updated {count} programme links.')

