"""Prepare pinned pure-Python packages on a fresh Neon function instance."""
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).parent
_cache = tempfile.TemporaryDirectory(prefix="pathways-")
packages = Path(_cache.name)


def install(pair):
    url, expected = pair
    if not url.startswith("https://files.pythonhosted.org/") or not url.endswith("-none-any.whl"):
        raise ValueError("Expected a pure Python wheel from PyPI")
    for attempt in range(2):
        try:
            with urlopen(url, timeout=15) as response:
                wheel = response.read(16 * 1024 * 1024)
            break
        except OSError:
            if attempt:
                raise
    if hashlib.sha256(wheel).hexdigest() != expected:
        raise ValueError("Wheel verification failed")
    with ZipFile(io.BytesIO(wheel)) as archive:
        archive.extractall(packages)


if not (ROOT / ".neon/site-packages/django").is_dir():
    wheels = json.loads((ROOT / "neon-wheels.json").read_text())
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(install, wheels.items()))
    sys.path.insert(0, str(packages))

from neon_app import app
