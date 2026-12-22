"""Non-destructive release checks. No external email, push or inference requests."""
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings
from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone
from core.models import CollegeCourse


class Command(BaseCommand):
    help = 'Check operational prerequisites. Use --local for isolated rehearsal.'

    def add_arguments(self, parser):
        parser.add_argument('--local', action='store_true')

    def handle(self, local, **options):
        problems = []
        def check(condition, label):
            self.stdout.write(('PASS  ' if condition else 'CHECK ') + label)
            if not condition:
                problems.append(label)
        executor = MigrationExecutor(connection)
        check(not executor.migration_plan(executor.loader.graph.leaf_nodes()), 'Migrations applied')
        check(not settings.DEBUG, 'Debug disabled')
        check(settings.REVIEWED_ONLY, 'Source review filter enabled')
        check(CollegeCourse.listed().filter(reviewed_on__lte=timezone.localdate()).exists(),
              'Reviewed programme links present')
        check((Path(settings.STATIC_ROOT)/'coach.js').is_file(), 'Collected assets')
        check(settings.CACHES['default']['BACKEND'].endswith('DatabaseCache'), 'Shared cache configured')
        cache.set('readiness-probe', 'ok', 10)
        check(cache.get('readiness-probe') == 'ok', 'Cache read and write')
        if not local:
            check(not settings.LOCAL_PREVIEW, "Preview mode disabled")
            site = urlsplit(settings.SITE_URL)
            check(site.scheme == 'https' and site.hostname in settings.ALLOWED_HOSTS
                  and site.hostname not in ('localhost','127.0.0.1'), 'HTTPS public origin configured')
            check(bool(settings.EMAIL_HOST and not settings.DEFAULT_FROM_EMAIL.endswith('.invalid')),
                  'SMTP and sender configured')
            check(bool(settings.VAPID_PUBLIC_KEY and Path(settings.VAPID_PRIVATE_KEY).is_file()
                       and settings.VAPID_CONTACT and 'example.org' not in settings.VAPID_CONTACT),
                  'Browser push credentials configured')
            check(bool(cache.get('reminders:heartbeat')), 'Recent scheduler heartbeat')
        if problems:
            raise CommandError(f'{len(problems)} checks require attention.')
        self.stdout.write('Local rehearsal passed.' if local else 'Configuration checks passed. Verify live delivery separately.')

