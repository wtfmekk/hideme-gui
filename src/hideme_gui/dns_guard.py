"""Root-only, runtime resolver content check; never change DNS."""
import hashlib
import os
from pathlib import Path
import re
import stat

RESOLVER = Path("/etc/resolv.conf")
BASELINE = Path("/run/hideme-gui-controller/dns-baseline")
LIMIT = 1024 * 1024


def fingerprint(path=RESOLVER):
    # A managed resolv.conf symlink is legitimate. Read only a regular file.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError
        raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError
        return hashlib.sha256(raw).hexdigest()


def pending(path=BASELINE):
    try:
        path.lstat()
        return True
    except FileNotFoundError:
        return False


def prepare(path=BASELINE, resolver=RESOLVER):
    # Caller holds the private root-only operation lock.
    if pending(path):
        return False
    digest = fingerprint(resolver)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW |
                 os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(digest)
        stream.flush()
        os.fsync(stream.fileno())
    return True


def verify_and_clear(path=BASELINE, resolver=RESOLVER, owner=0):
    """Preserve baseline on mismatch or invalid data; absence is unverified."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return "absent"
    except OSError:
        return "unknown"
    try:
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner
                    or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
                return "unknown"
            old = stream.read(65)
        if re.fullmatch(b"[0-9a-f]{64}", old) is None:
            return "unknown"
        if fingerprint(resolver).encode("ascii") != old:
            return "mismatch"
        path.unlink()
        return "match"
    except (OSError, ValueError):
        return "unknown"
