import os
os.environ["DATABASE_URL"] = os.environ["DATABASE_URL_UNPOOLED"]
from neon_runtime import app
from django.core.management import call_command
from django.db import connection, transaction
from CarrierApp.models import Question, Login
from core.models import Course

from concurrent.futures import ThreadPoolExecutor

def initialize():
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(401827352)')
        call_command("migrate", interactive=False, verbosity=0)
        call_command("createcachetable", verbosity=0)
        if not Course.objects.exists() and not Question.objects.exists() and not Login.objects.exists():
            call_command("loaddata", "catalogue", "questions", verbosity=0)
        call_command("import_programmes")
    connection.close()

with ThreadPoolExecutor(max_workers=1) as pool:
    pool.submit(initialize).result()
