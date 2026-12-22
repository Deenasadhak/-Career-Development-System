"""One model slot per local server. Never queue a request behind a CPU-bound job."""
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from hashlib import sha256
from threading import BoundedSemaphore

import requests
from django.conf import settings
from django.core.cache import cache

pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='career-model')
slot = BoundedSemaphore(1)
logger = logging.getLogger(__name__)


def _generate(payload, key, ttl):
    began = time.monotonic()
    last_update = 0
    try:
        chunks = []
        with requests.Session() as client:
            client.trust_env = False
            with client.post('http://127.0.0.1:11434/api/chat', json=payload,
                             timeout=(2, 180), stream=True, allow_redirects=False) as response:
                response.raise_for_status()
                for line in response.iter_lines(chunk_size=1):
                    if time.monotonic() - began > 240:
                        break
                    if not line:
                        continue
                    data = json.loads(line)
                    if data.get('error'):
                        break
                    chunks.append(data.get('message', {}).get('content', ''))
                    if chunks[-1] and time.monotonic() - last_update > 1.5:
                        cache.set(key + ':partial', ''.join(chunks), 180)
                        last_update = time.monotonic()
                    if data.get('done'):
                        text = ''.join(chunks).strip()
                        if text and data.get('done_reason') != 'length':
                            cache.set(key, text, ttl)
                            return text
                        break
    except (requests.RequestException, ValueError, TypeError, AttributeError) as error:
        logger.warning('Local generation failed (%s)', type(error).__name__)
    finally:
        from django.db import close_old_connections
        try:
            cache.delete_many([key + ':pending', key + ':partial'])
        finally:
            close_old_connections()
            slot.release()
    return ''


def generate(payload, owner, report, refresh=False, poll=False):
    digest = sha256(json.dumps([owner, payload], sort_keys=True).encode()).hexdigest()
    key = 'local-answer:' + digest
    if not refresh:
        cached = cache.get(key)
        if cached:
            return 'cached', cached
    if cache.get(key + ':pending'):
        return 'pending', cache.get(key + ':partial', '')
    if poll:
        return 'offline', ''
    if not slot.acquire(blocking=False):
        return 'busy', ''
    try:
        if refresh:
            cache.delete(key)
        cache.set(key + ':pending', True, 300)
        future = pool.submit(_generate, payload, key, 3600 if report else 600)
    except Exception:
        slot.release()
        raise
    try:
        text = future.result(timeout=settings.AI_WAIT_SECONDS)
        return ('ready', text) if text else ('offline', '')
    except TimeoutError:
        return 'pending', cache.get(key + ':partial', '')

