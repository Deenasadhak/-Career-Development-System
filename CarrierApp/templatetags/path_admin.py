from django import template
from django.apps import apps

register = template.Library()


@register.simple_tag
def overview(app_list):
    """Only count records in modules this admin is permitted to browse."""
    allowed = {(app['app_label'], model['object_name']): model
               for app in app_list for model in app['models'] if model.get('admin_url')}
    cards = []
    for label, name, title, icon in (
        ('CarrierApp', 'Student', 'Students', 'students'),
        ('core', 'College', 'Colleges', 'college'),
        ('core', 'Course', 'Courses', 'book'),
        ('core', 'CareerPath', 'Career paths', 'path'),
    ):
        model = allowed.get((label, name))
        if model and (model['perms']['view'] or model['perms']['change']):
            cards.append(dict(title=title, icon=icon, url=model['admin_url'],
                              count=apps.get_model(label, name).objects.count()))
    return cards


@register.filter
def section_name(app):
    return {'CarrierApp': 'Students & assessments', 'core': 'Academic catalogue',
            'auth': 'Access control'}.get(app['app_label'], app['name'])


@register.filter
def record_name(model):
    return {'Login': 'User accounts', 'Mark': 'Assessment results',
            'CollegeCourse': 'College offerings', 'KeralaReference': 'District references',
            'CareerPath': 'Career paths'}.get(model['object_name'], model['name'])
