"""Create a local VAPID key once, printing only the public application key."""
import base64
import sys
from pathlib import Path

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid

if __name__ == '__main__':
    path = Path(sys.argv[1])
    if not path.exists():
        key = Vapid()
        key.generate_keys()
        key.save_key(str(path))
        path.chmod(0o600)
    public = Vapid.from_file(str(path)).public_key
    raw = public.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    print(base64.urlsafe_b64encode(raw).decode().rstrip('='))
