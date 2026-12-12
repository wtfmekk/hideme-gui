"""Privileged token readiness and explicit renewal, never tunnel control."""
import base64
import binascii
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from .backend import BackendError, DEFAULT_SOCKET, read_state
from .privileged import check_socket, authorized_invocation, operation_lock, LOCK_DIR

TOKEN_PATH = Path("/etc/hide.me/accessToken.txt")
CLI = "/usr/bin/hide.me"
CA = "/usr/share/hide.me/CA.pem"
HOST = "free.hideservers.net"
MAX_TOKEN = 65536
RESULTS = frozenset({
    "missing", "malformed", "unsafe", "present_unverified", "renewed",
    "rejected", "timeout", "failed", "busy", "service_not_idle",
    "service_unavailable", "changed",
})


class TokenProblem(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _trusted_parent(path, owner):
    for parent in path.parents:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != owner or info.st_mode & 0o022:
            raise TokenProblem("unsafe")


def _decode(raw):
    # Go's StdEncoding ignores CR/LF only; do not accept spaces or arbitrary bytes.
    if not raw or len(raw) > MAX_TOKEN:
        raise TokenProblem("malformed")
    try:
        decoded = base64.b64decode(raw.replace(b"\r", b"").replace(b"\n", b""), validate=True)
    except (ValueError, binascii.Error):
        raise TokenProblem("malformed") from None
    if not decoded:
        raise TokenProblem("malformed")
    return raw


def read_token(path=TOKEN_PATH, owner=0, check_parents=True):
    """Read bounded data from an owned regular file, never a symlink or FIFO."""
    path = Path(path)
    try:
        if check_parents:
            _trusted_parent(path, owner)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        raise TokenProblem("missing") from None
    except OSError:
        raise TokenProblem("unsafe") from None
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) not in (0o400, 0o600)):
            raise TokenProblem("unsafe")
        return _decode(stream.read(MAX_TOKEN + 1))


def readiness():
    try:
        read_token()
        return "present_unverified"
    except TokenProblem as exc:
        return exc.code


def _renew_file(old, path, owner=0, check_parents=True):
    """Use upstream TLS/pinning and token command on a private staged copy.

    The upstream CLI can exit zero on request failure. Require its exact
    success marker as well as a correctly formatted staged token.
    """
    with tempfile.TemporaryDirectory(prefix=".hideme-renew-", dir=path.parent) as directory:
        stage = Path(directory) / "accessToken.txt"
        with os.fdopen(os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            stream.write(old)
        cmd = (CLI, "--ca", CA, "--rest-timeout=30s", "-t", str(stage), "token", HOST)
        try:
            result = subprocess.run(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE, cwd=directory,
                env={"PATH": "/usr/bin", "HOME": directory, "LANG": "C"},
                timeout=45, check=False,
            )
        except subprocess.TimeoutExpired:
            return "timeout"
        except OSError:
            return "failed"
        # Inspect fixed upstream messages only; never emit or save raw logs.
        lines = result.stderr.splitlines()
        marker = ("AcTo: Access-Token stored in " + str(stage)).encode()
        if result.returncode != 0 or not any(line.endswith(marker) for line in lines):
            if any(line.endswith(b"Access-Token request failed: bad HTTP status 401") for line in lines):
                return "rejected"
            if any(b"timeout" in line.lower() or b"deadline exceeded" in line.lower() for line in lines):
                return "timeout"
            return "failed"
        try:
            read_token(stage, owner, check_parents)
            if read_token(path, owner, check_parents) != old:
                return "changed"
        except TokenProblem:
            return "failed"
        # Same filesystem, private staged file, atomic replacement. Existing
        # token is untouched on failure. Assumes other root tools cooperate.
        os.chmod(stage, 0o600)
        with stage.open("rb") as stream:
            os.fsync(stream.fileno())
        os.replace(stage, path)
        return "renewed"


# Keep the token helper independent of the live networking implementation.
PENDING = (LOCK_DIR / "recovery.json", LOCK_DIR / "dns-baseline",
           Path("/run/hideme-gui-switch-guard"))


def live_idle():
    """Only an explicitly loaded, inactive unit and absent journals allow renewal."""
    result = subprocess.run(
        ("/usr/bin/systemctl", "--no-ask-password", "show",
         "--property=LoadState,ActiveState,SubState,MainPID", "hideme-gui-live.service"),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        cwd="/", env={"PATH": "/usr/bin", "LANG": "C", "LC_ALL": "C"},
        timeout=5, check=False)
    if result.returncode:
        raise OSError("Unit status unavailable")
    fields = result.stdout.splitlines()
    if len(fields) != 4 or set(fields) != {
            b"LoadState=loaded", b"ActiveState=inactive", b"SubState=dead", b"MainPID=0"}:
        return False
    for path in PENDING:
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        return False
    return True


def renew():
    """Serialize with live operations through staging and token replacement."""
    try:
        with operation_lock():
            try:
                if not live_idle():
                    return "service_not_idle"
                check_socket(DEFAULT_SOCKET)
                if read_state(DEFAULT_SOCKET).code != "clean":
                    return "service_not_idle"
            except (BackendError, OSError, subprocess.SubprocessError):
                return "service_unavailable"
            old = read_token()
            return _renew_file(old, TOKEN_PATH)
    except BlockingIOError:
        return "busy"
    except TokenProblem as exc:
        return exc.code
    except OSError:
        return "failed"


def main():
    args = sys.argv[1:]
    if args not in (["check"], ["refresh"]) or not authorized_invocation(os.geteuid(), [], os.environ.get("PKEXEC_UID")):
        return 2
    # Limit file mode even if the parent process has an unusual umask.
    os.umask(0o077)
    try:
        code = readiness() if args == ["check"] else renew()
    except Exception:
        code = "failed"
    print(json.dumps({"version": 1, "token_status": code if code in RESULTS else "failed"}))
    return 0
