"""Authorized controller for one dedicated root-only upstream service.

All inputs are allowlisted. No raw API replies, routing mutations, or credentials
are exposed to the GUI. A failed/unknown cleanup never reports disconnected.
"""
import fcntl
import json
import os
from pathlib import Path
import socket
import select
import stat
import struct
import subprocess
import sys
from contextlib import contextmanager

from .backend import UnixHTTPConnection, MAX_RESPONSE, parse_state
from .privileged import authorized_invocation, check_socket
from .preflight import snapshot, ENV, KEYS
from . import dns_guard, recovery, switch_guard
from .live_protocol import HOSTS, valid_args, MESSAGES, progress_frame, CANCEL_BYTE

UNIT = "hideme-gui-live.service"
SOCKET = "/run/hideme-gui-live/control.sock"
LOCK_DIR = Path("/run/hideme-gui-controller")
_progress_enabled = False
_cancel_enabled = False


class Cancelled(Exception):
    """An explicit cooperative request at a safe operation boundary."""


def cancel_requested():
    # Read only from a pipe belonging to this authorized invocation. Never
    # block, read a file/terminal, accept parameters, or interpret EOF as cancel.
    global _cancel_enabled
    if not _cancel_enabled:
        return False
    try:
        if not stat.S_ISFIFO(os.fstat(0).st_mode):
            _cancel_enabled = False
            return False
        if not select.select([0], [], [], 0)[0]:
            return False
        value = os.read(0, 1)
        # One request maximum; unexpected input or EOF disables this channel.
        _cancel_enabled = False
        return value == CANCEL_BYTE
    except (OSError, ValueError):
        _cancel_enabled = False
        return False


def cancellation_boundary():
    if cancel_requested():
        raise Cancelled


def emit_progress(stage):
    # Advisory output only. Never let a closed/full diagnostic pipe change
    # an authorized networking operation or its cleanup result. Frames are
    # fixed and shorter than PIPE_BUF; skip output when not writable.
    if not _progress_enabled:
        return
    try:
        frame = progress_frame(stage)
        if select.select([], [2], [], 0)[1]:
            os.write(2, frame)
    except (OSError, ValueError):
        pass


def systemctl(*args, timeout=5):
    return subprocess.run(("/usr/bin/systemctl", "--no-ask-password", *args, UNIT),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, cwd="/", env=ENV,
                          timeout=timeout, check=False)


def unit_info():
    result = systemctl("show", "--property=LoadState,ActiveState,SubState,MainPID")
    if result.returncode != 0:
        raise ValueError
    fields = dict(line.split("=", 1) for line in result.stdout.decode("ascii").splitlines())
    if fields.get("LoadState") != "loaded":
        raise ValueError
    active = fields["ActiveState"]
    pid = int(fields["MainPID"])
    if pid < 0:
        raise ValueError
    return active, fields["SubState"], pid


def stopped(info):
    return info[0] in ("inactive", "failed") and info[2] == 0


def clear_routes(snap):
    return set(snap["checks"]) == set(KEYS) and all(
        value == "clear" for value in snap["checks"].values())


@contextmanager
def operation_lock():
    LOCK_DIR.mkdir(mode=0o700, exist_ok=True)
    info = LOCK_DIR.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
        raise PermissionError
    fd = os.open(LOCK_DIR / "operation.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW |
                 os.O_CLOEXEC | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise PermissionError
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


class OwnedConnection(UnixHTTPConnection):
    def __init__(self, pid, timeout):
        super().__init__(SOCKET, timeout)
        self.pid = pid

    def connect(self):
        super().connect()
        try:
            pid, uid, _ = struct.unpack("3i", self.sock.getsockopt(
                socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
            if uid != 0 or pid != self.pid:
                raise PermissionError
        except BaseException:
            self.close()
            raise


def request(operation, host=None):
    if operation == "configure" and host in HOSTS:
        method, path = "POST", "/configuration"
        body = json.dumps({"Rest": {"Host": host + ".hideservers.net"}}).encode("ascii")
    elif operation in ("state", "connect", "destroy", "disconnect") and host is None:
        method, path, body = "GET", "/" + operation, None
    else:
        raise ValueError
    active, sub, pid = unit_info()
    if active != "active" or sub != "running" or pid <= 0:
        raise ValueError
    check_socket(SOCKET)
    conn = OwnedConnection(pid, 45 if operation in ("connect", "destroy", "disconnect") else 5)
    try:
        conn.request(method, path, body=body, headers={
            "Connection": "close", "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError
        obj = json.loads(raw)
        if operation == "configure":
            if not isinstance(obj, dict) or "error" in obj or obj.get("result") is not True:
                raise ValueError
            return True
        return parse_state(obj).code
    finally:
        conn.close()


def status():
    info = unit_info()
    if stopped(info):
        if not clear_routes(snapshot()):
            return "recovery"
        return "dns_recovery" if dns_guard.pending() or recovery.pending() else "stopped"
    if info[0] == "active" and request("state") == "connected":
        return "connected"
    return "recovery"


def cleanup(force_stop=False, allow_recovery=False):
    # Stop only our fixed unit; explicit recovery may reconcile a confirmed journal.
    try:
        info = unit_info()
        if info[0] == "active":
            try:
                request("destroy")
            except Exception:
                pass  # Lost reply / busy upstream; service shutdown is the fallback.
        if force_stop or not stopped(info):
            if systemctl("stop", timeout=85).returncode != 0:
                return False
        emit_progress("verify_routes")
        final = unit_info()
        if not stopped(final):
            return False
        if not clear_routes(snapshot()):
            if not allow_recovery:
                return False
            emit_progress("recover")
            if not recovery.recover(lambda: stopped(unit_info())):
                return False
            if not stopped(unit_info()) or not clear_routes(snapshot()):
                return False
        if final[0] == "failed":
            if systemctl("reset-failed").returncode != 0:
                return False
            return stopped(unit_info())
        return True
    except Exception:
        return False


def finish_cleanup(failed=False, cancelled=False, switching=False):
    # Failure rollback retains conservative non-mutating behavior; explicit
    # Disconnect/recovery is required for journal-based repair.
    emit_progress("switch_shutdown" if switching else ("cancel_cleanup" if cancelled else ("rollback" if failed else "shutdown")))
    if not cleanup(force_stop=failed, allow_recovery=not failed and not switching):
        return "recovery"
    emit_progress("verify_dns")
    # If routes were already absent, a crash may still have left DNS behind.
    if not failed and not switching and recovery.pending():
        if dns_guard.pending() and not recovery.restore_dns_if_confirmed():
            # A prepared journal can still be cleared on an ordinary match.
            pass
    dns = dns_guard.verify_and_clear()
    if (cancelled or switching) and dns != "match":
        return "dns_recovery"
    if dns == "absent" and recovery.pending():
        if not recovery.original_matches():
            return "dns_recovery"
    if dns in ("match", "absent"):
        recovery.clear()
    if dns == "match":
        if cancelled:
            return "cancelled_dns_verified"
        return "failed_dns_verified" if failed else "stopped_dns_verified"
    if dns == "absent":
        return "failed_clean" if failed else "stopped"
    return "dns_recovery"


def connect(host):
    if host not in HOSTS:
        return "blocked"
    emit_progress("preflight")
    info = unit_info()
    if not stopped(info):
        return "blocked"
    snap = snapshot()
    if snap["token"] != "present_unverified" or not clear_routes(snap):
        return "blocked"
    if cancel_requested():
        if recovery.pending() or dns_guard.pending():
            return "dns_recovery"
        return "cancelled_before_start"
    emit_progress("prepare")
    try:
        if recovery.pending() or not dns_guard.prepare():
            return "dns_recovery"
        if not recovery.prepare():
            return "dns_recovery"
    except (OSError, ValueError):
        return "dns_recovery"
    stage = "start"
    # After start is attempted, always reconcile on failure, even if start
    # returned an error or timed out. No automatic retry / token renewal.
    try:
        emit_progress(stage)
        cancellation_boundary()
        if systemctl("start", timeout=20).returncode != 0:
            raise ValueError
        stage = "initial_state"
        emit_progress(stage)
        cancellation_boundary()
        if request("state") != "clean":
            raise ValueError
        stage = "configure"
        emit_progress(stage)
        cancellation_boundary()
        request("configure", host)
        stage = "connect"
        emit_progress(stage)
        cancellation_boundary()
        if request("connect") != "connected":
            raise ValueError
        stage = "connected_state"
        emit_progress(stage)
        cancellation_boundary()
        if request("state") != "connected":
            raise ValueError
        stage = "journal"
        emit_progress(stage)
        cancellation_boundary()
        recovery.confirm(unit_info)
        cancellation_boundary()
        return "connected"
    except Cancelled:
        # Use existing failure rollback, never targeted route mutations on
        # an unconfirmed session. Only verified DNS restoration is success.
        return finish_cleanup(failed=True, cancelled=True)
    except Exception as exc:
        if isinstance(exc, recovery.ConfirmationError) and str(exc) in (
                "journal", "service", "interface", "inventory", "resolver", "tag"):
            stage = str(exc)
        result = finish_cleanup(failed=True)
        if result == "failed_dns_verified":
            return "failed_at_" + stage
        return result


def switch(host):
    """VM-only guarded switch; retain independent guard until explicit disconnect."""
    if host not in HOSTS:
        return "blocked"
    if not switch_guard.lab_enabled():
        return "switch_lab_required"
    emit_progress("switch_check")
    info = unit_info()
    if info[0:2] != ("active", "running") or info[2] <= 0:
        return "recovery"
    if request("state") != "connected":
        return "recovery"
    # Require a confirmed tagged managed session and a DNS baseline before
    # disrupting it. Never adopt an unrelated interface or official client.
    if not dns_guard.pending():
        return "dns_recovery"
    obj = recovery.read_private()
    if obj["phase"] != "confirmed" or recovery.link() != obj["link"]:
        return "recovery"
    snap = snapshot()
    if snap["token"] != "present_unverified":
        return "switch_token_missing"
    if unit_info() != info:
        return "recovery"
    if cancel_requested():
        return "switch_cancelled_unchanged"
    if not switch_guard.marked_transport():
        return "switch_guard_recovery" if switch_guard.pending() else "switch_guard_unavailable"
    emit_progress("switch_guard")
    if not switch_guard.ensure():
        return "switch_guard_recovery" if switch_guard.pending() else "switch_guard_unavailable"
    # Guard is verified before teardown. It is independent of the backend
    # and deliberately survives every later result.
    if cancel_requested():
        return "switch_cancelled_unchanged"
    if unit_info() != info or not switch_guard.verified():
        return "switch_guard_recovery"
    result = finish_cleanup(switching=True)
    if result != "stopped_dns_verified" or recovery.pending() or dns_guard.pending():
        return "switch_guard_recovery"
    if not switch_guard.verified():
        return "switch_guard_recovery"
    emit_progress("switch_gap")
    if cancel_requested():
        return "switch_cancelled_held"
    result = connect(host)
    if not switch_guard.verified():
        return "switch_guard_recovery"
    if result == "connected":
        if not switch_guard.marked_transport():
            return "switch_guard_recovery"
        emit_progress("switch_guard_retained")
        return "connected"
    if result in ("cancelled_before_start", "cancelled_dns_verified"):
        return "switch_cancelled_held"
    if result in ("recovery", "dns_recovery", "failed_clean", "blocked"):
        return "switch_guard_recovery"
    return "switch_failed_held"


def test_hold():
    """Explicit lab operation: remove peer/routes but retain upstream hold rules.

    Only our dedicated connected backend, with a pending DNS baseline. Never
    auto-reconnect, stop or destroy on an uncertain reply; report recovery.
    """
    info = unit_info()
    if info[0] != "active" or info[1] != "running" or info[2] <= 0:
        return "hold_blocked"
    if not dns_guard.pending() or request("state") != "connected":
        return "hold_blocked"
    try:
        if request("disconnect") == "routed" and request("state") == "routed":
            return "hold_routed"
    except Exception:
        pass
    return "recovery"


def explicit_disconnect():
    result = finish_cleanup()
    if not switch_guard.pending():
        return result
    if result not in ("stopped", "stopped_dns_verified"):
        return "switch_guard_recovery"
    if recovery.pending() or dns_guard.pending() or not stopped(unit_info()) or not clear_routes(snapshot()):
        return "switch_guard_recovery"
    emit_progress("switch_guard_release")
    if not switch_guard.release():
        return "switch_guard_recovery"
    return result


def dispatch(args):
    if not valid_args(args):
        return "unavailable"
    try:
        with operation_lock():
            if args[0] == "connect":
                if switch_guard.pending():
                    return "switch_guard_recovery"
                return connect(args[1])
            if args[0] == "switch":
                return switch(args[1])
            if args[0] == "disconnect":
                return explicit_disconnect()
            if args[0] == "test-hold":
                if switch_guard.pending():
                    return "switch_guard_recovery"
                emit_progress("hold")
                return test_hold()
            emit_progress("status")
            result = status()
            if switch_guard.pending() and (result != "connected" or not switch_guard.verified()):
                return "switch_guard_recovery"
            return result
    except BlockingIOError:
        return "busy"
    except Exception:
        return "recovery"


def main():
    global _progress_enabled, _cancel_enabled
    args = sys.argv[1:]
    if not valid_args(args) or not authorized_invocation(os.geteuid(), [], os.environ.get("PKEXEC_UID")):
        return 2
    os.umask(0o077)
    _progress_enabled = True
    _cancel_enabled = args[0] in ("connect", "switch")
    try:
        code = dispatch(args)
    finally:
        _progress_enabled = False
        _cancel_enabled = False
    print(json.dumps({"version": 1, "result": code if code in MESSAGES else "recovery"}))
    return 0
