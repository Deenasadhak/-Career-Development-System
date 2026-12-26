"""ASGI entrypoint for the Neon Free demonstration."""
import os
from pathlib import Path
from urllib.parse import urlsplit

origin = os.environ['PATHWAYS_ORIGIN'].rstrip('/')
host = urlsplit(origin).hostname
if not host or not host.endswith('.neon.tech') or origin != 'https://' + host:
    raise RuntimeError('Set PATHWAYS_ORIGIN to the HTTPS function origin.')
os.environ.update(
    DJANGO_SETTINGS_MODULE='Carrier_Counsil.settings',
    DEBUG='false', LOCAL_PREVIEW='false', HOSTED_DEMO='true',
    SECRET_KEY=os.environ['PATHWAYS_SECRET'],
    PATHWAYS_DATABASE_URL=os.environ['DATABASE_URL'],
    ALLOWED_HOSTS=host, SITE_URL=origin, REVIEWED_ONLY='true',
    SHARED_CACHE='true', STATIC_ROOT=str(Path(__file__).parent / 'staticfiles'),
)

from django.core.asgi import get_asgi_application
from django.conf import settings

# Trust only the single, operator-configured proxy hostname, never a wildcard.
proxy = os.getenv('PATHWAYS_PROXY_ORIGIN', '').rstrip('/')
if proxy:
    proxy_host = urlsplit(proxy).hostname
    if not proxy_host or not proxy_host.endswith('.netlify.app') or proxy != 'https://' + proxy_host:
        raise RuntimeError('Expected the exact HTTPS Netlify site origin.')
    settings.ALLOWED_HOSTS = [host, proxy_host]
    settings.CSRF_TRUSTED_ORIGINS = [proxy, origin]
settings.WHITENOISE_USE_FINDERS = True
settings.DATABASES['default']['CONN_MAX_AGE'] = 0

application = get_asgi_application()


async def app(scope, receive, send):
    if scope['type'] == 'http':
        # The public function origin is HTTPS-only.
        scope = dict(scope, scheme='https')
    await application(scope, receive, send)
