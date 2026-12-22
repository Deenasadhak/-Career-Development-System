"""Run the public demo behind Render's HTTPS proxy with external PostgreSQL."""
import os
import re


def configure():
    host = os.environ["RENDER_EXTERNAL_HOSTNAME"]
    if not re.fullmatch(r"[a-z0-9-]+[.]onrender[.]com", host):
        raise RuntimeError("Expected the service hostname assigned by Render.")
    if not os.getenv("PATHWAYS_DATABASE_URL"):
        raise RuntimeError("Configure persistent PostgreSQL before serving requests.")
    os.environ.update(
        DJANGO_SETTINGS_MODULE="Carrier_Counsil.settings",
        DEBUG="false", LOCAL_PREVIEW="false", TRUST_PROXY="true",
        ALLOWED_HOSTS=host, SITE_URL="https://" + host,
        REVIEWED_ONLY="true", SHARED_CACHE="true", HOSTED_DEMO="true",
    )


def prepare():
    import django
    django.setup()
    from django.core.management import call_command
    from django.db import transaction, connections
    from CarrierApp.models import Question, Login
    from core.models import Course

    call_command("migrate", interactive=False)
    call_command("createcachetable")
    with transaction.atomic():
        if not Course.objects.exists() and not Question.objects.exists() and not Login.objects.exists():
            call_command("loaddata", "catalogue", "questions")
    call_command("import_programmes")
    call_command("collectstatic", interactive=False)
    call_command("readiness", local=True)
    connections.close_all()


if __name__ == "__main__":
    configure()
    prepare()
    from waitress import serve
    from Carrier_Counsil.wsgi import application
    # This container only accepts traffic from the platform proxy.
    serve(application, host="0.0.0.0", port=int(os.getenv("PORT", "8080")),
          threads=4, trusted_proxy="*", trusted_proxy_count=1,
          trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto"},
          max_request_body_size=2 * 1024 * 1024)
