"""Single-instance HTTPS proxy deployment with an attached persistent volume."""
import os
from pathlib import Path
import re
import secrets


def configure():
    os.umask(0o077)
    host = os.getenv("PUBLIC_HOST", "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*[.][a-z]{2,}", host):
        raise RuntimeError("Set PUBLIC_HOST to the public DNS hostname.")
    volume = Path(os.environ["RAILWAY_VOLUME_MOUNT_PATH"])
    if not volume.is_absolute() or not volume.is_dir():
        raise RuntimeError("Attach the persistent data volume first.")
    state = volume / "pathways"
    state.mkdir(mode=0o700, exist_ok=True)
    secret = state / "django.key"
    if not secret.exists():
        with secret.open("x", encoding="ascii") as fp:
            fp.write(secrets.token_urlsafe(64))
    os.environ.update(
        DJANGO_SETTINGS_MODULE="Carrier_Counsil.settings",
        SECRET_KEY=secret.read_text(encoding="ascii").strip(),
        DEBUG="false", LOCAL_PREVIEW="false", TRUST_PROXY="true",
        ALLOWED_HOSTS=host + ",healthcheck.railway.app",
        SITE_URL="https://" + host, REVIEWED_ONLY="true", SHARED_CACHE="true",
        DATABASE_PATH=str(state / "app.sqlite3"),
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
