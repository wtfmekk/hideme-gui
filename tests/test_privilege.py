import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from hideme_gui.backend import BackendError, ErrorKind, State
from hideme_gui.helper_client import COMMAND, parse_reply, request_status
from hideme_gui.privileged import authorized_invocation, check_socket, main, status_response


class InvocationTests(unittest.TestCase):
    def test_valid_shape(self):
        self.assertTrue(authorized_invocation(0, [], "1000"))

    def test_reject_invalid(self):
        for args in ((1000, [], "1000"), (0, ["connect"], "1000"),
                     (0, [], None), (0, [], "0"), (0, [], "-1"),
                     (0, [], "abc"), (0, [], "１"), (0, [], "9"*100)):
            with self.subTest(args=args):
                self.assertFalse(authorized_invocation(*args))

    @patch("hideme_gui.privileged.status_response")
    @patch("hideme_gui.privileged.os.geteuid", return_value=1000)
    def test_main_denial_does_not_read(self, uid, status):
        self.assertEqual(main(), 2)
        status.assert_not_called()


class SocketTests(unittest.TestCase):
    def test_private_socket(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as sock:
            path = str(Path(tmp) / "s.sock")
            sock.bind(path)
            check_socket(path, owner=os.getuid())
            os.chmod(tmp, 0o755)
            with self.assertRaises(BackendError) as cm:
                check_socket(path, owner=os.getuid())
            self.assertEqual(cm.exception.kind, ErrorKind.PERMISSION)

    def test_wrong_owner(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as sock:
            path = str(Path(tmp) / "s.sock")
            sock.bind(path)
            with self.assertRaises(BackendError):
                check_socket(path, owner=os.getuid()+1)

    def test_reject_regular_file_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as sock:
            root = Path(tmp)
            (root / "file").touch()
            sock.bind(str(root / "real.sock"))
            (root / "alias.sock").symlink_to(root / "real.sock")
            for path in (root / "file", root / "alias.sock"):
                with self.subTest(path=path.name), self.assertRaises(BackendError):
                    check_socket(str(path), owner=os.getuid())

    def test_reject_parent_symlink(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as sock:
            root = Path(tmp)
            (root / "private").mkdir(mode=0o700)
            sock.bind(str(root / "private" / "s"))
            (root / "alias").symlink_to(root / "private", target_is_directory=True)
            with self.assertRaises(BackendError):
                check_socket(str(root / "alias" / "s"), owner=os.getuid())


class ContractTests(unittest.TestCase):
    @patch("hideme_gui.privileged.check_socket")
    @patch("hideme_gui.privileged.read_state", return_value=State("clean"))
    def test_status_fixed_socket(self, read, check):
        reply = status_response()
        check.assert_called_once_with("/run/hideme-dev/control.sock")
        read.assert_called_once_with("/run/hideme-dev/control.sock")
        self.assertEqual(parse_reply(json.dumps(reply).encode()).code, "clean")

    @patch("hideme_gui.privileged.check_socket", side_effect=RuntimeError("secret"))
    def test_internal_error_sanitized(self, check):
        self.assertEqual(status_response(), {"version": 1, "error": "internal"})

    @patch("hideme_gui.privileged.check_socket", side_effect=BackendError(ErrorKind.PERMISSION))
    @patch("hideme_gui.privileged.read_state")
    def test_permission_denial_no_upstream(self, read, check):
        self.assertEqual(status_response(), {"version": 1, "error": "permission"})
        read.assert_not_called()

    def test_strict_reply(self):
        for payload in (
            b"not json", b"x"*1025, b'{"version":true,"error":"permission"}',
            b'{"version":1,"error":"secret"}',
            b'{"version":1,"state":{"code":"secret","rx":null,"tx":null}}',
            b'{"version":1,"state":{"code":"connected","rx":true,"tx":null}}',
            b'{"version":1,"state":{"code":"clean","rx":null,"tx":null,"sessionToken":"secret"}}',
        ):
            with self.subTest(payload=payload), self.assertRaises(BackendError) as cm:
                parse_reply(payload)
            self.assertEqual(cm.exception.kind, ErrorKind.PROTOCOL)

    def test_known_error(self):
        with self.assertRaises(BackendError) as cm:
            parse_reply(b'{"version":1,"error":"permission"}')
        self.assertEqual(cm.exception.kind, ErrorKind.PERMISSION)


class ClientTests(unittest.TestCase):
    @patch("hideme_gui.helper_client.os.geteuid", return_value=1000)
    @patch("hideme_gui.helper_client.os.path.isfile", return_value=True)
    @patch("hideme_gui.helper_client.subprocess.run")
    def test_fixed_command(self, run, exists, uid):
        run.return_value = subprocess.CompletedProcess(COMMAND, 0, b'{"version":1,"state":{"code":"clean","rx":null,"tx":null}}')
        self.assertEqual(request_status().code, "clean")
        self.assertEqual(run.call_args.args[0], ("/usr/bin/pkexec", "/usr/lib/hideme-gui/status-helper"))
        self.assertNotIn("shell", run.call_args.kwargs)
        self.assertEqual(run.call_args.kwargs["cwd"], "/")
        self.assertEqual(run.call_args.kwargs["stderr"], subprocess.DEVNULL)

    @patch("hideme_gui.helper_client.os.geteuid", return_value=1000)
    @patch("hideme_gui.helper_client.os.path.isfile", return_value=True)
    @patch("hideme_gui.helper_client.subprocess.run")
    def test_canceled(self, run, exists, uid):
        run.return_value = subprocess.CompletedProcess(COMMAND, 126, b"secret")
        with self.assertRaises(BackendError) as cm:
            request_status()
        self.assertEqual(cm.exception.kind, ErrorKind.DISMISSED)

    @patch("hideme_gui.helper_client.os.geteuid", return_value=1000)
    @patch("hideme_gui.helper_client.os.path.isfile", return_value=False)
    @patch("hideme_gui.helper_client.subprocess.run")
    def test_missing_helper(self, run, exists, uid):
        with self.assertRaises(BackendError) as cm:
            request_status()
        self.assertEqual(cm.exception.kind, ErrorKind.UNAVAILABLE)
        run.assert_not_called()

    @patch("hideme_gui.helper_client.os.geteuid", return_value=0)
    @patch("hideme_gui.helper_client.subprocess.run")
    def test_root_client_denied(self, run, uid):
        with self.assertRaises(BackendError):
            request_status()
        run.assert_not_called()

    @patch("hideme_gui.helper_client.os.geteuid", return_value=1000)
    @patch("hideme_gui.helper_client.os.path.isfile", return_value=True)
    @patch("hideme_gui.helper_client.subprocess.run", side_effect=subprocess.TimeoutExpired(COMMAND, 120))
    def test_timeout(self, run, exists, uid):
        with self.assertRaises(BackendError) as cm:
            request_status()
        self.assertEqual(cm.exception.kind, ErrorKind.TIMEOUT)


class PolicyTests(unittest.TestCase):
    def test_policy_defaults(self):
        root = Path(__file__).resolve().parents[1]
        policy = ET.parse(root / "packaging/polkit/org.hideme_gui.status.policy")
        action = policy.find("action")
        self.assertEqual(action.get("id"), "org.hideme_gui.status")
        self.assertEqual(action.findtext("defaults/allow_any"), "no")
        self.assertEqual(action.findtext("defaults/allow_inactive"), "no")
        self.assertEqual(action.findtext("defaults/allow_active"), "auth_admin")
        self.assertEqual(action.findtext("annotate"), COMMAND[1])
        self.assertEqual(action.find("annotate").get("key"), "org.freedesktop.policykit.exec.path")
        self.assertTrue((root / "packaging/polkit/status-helper").read_text().startswith("#!/usr/bin/python3 -IS\n"))


class AuthorizationOutcomeTests(unittest.TestCase):
    @patch("hideme_gui.helper_client.os.geteuid", return_value=1000)
    @patch("hideme_gui.helper_client.os.path.isfile", return_value=True)
    @patch("hideme_gui.helper_client.subprocess.run")
    def test_launch_failure_is_not_service_denial(self, run, exists, uid):
        run.return_value = subprocess.CompletedProcess(COMMAND, 127, b"secret")
        with self.assertRaises(BackendError) as cm:
            request_status()
        self.assertEqual(cm.exception.kind, ErrorKind.AUTHORIZATION_FAILED)
        self.assertNotIn("secret", str(cm.exception))

    def test_preflight_and_token_cli_use_fixed_outcomes(self):
        from hideme_gui import token_client, preflight_client
        for client, args in ((token_client, ["check"]), (preflight_client, [])):
            for code, kind in ((126, ErrorKind.DISMISSED), (127, ErrorKind.AUTHORIZATION_FAILED)):
                reply = subprocess.CompletedProcess([], code, b"secret")
                with patch("sys.argv", ["test", *args]), patch("os.geteuid", return_value=1000), \
                        patch("os.path.isfile", return_value=True), patch("subprocess.run", return_value=reply), \
                        patch("builtins.print") as output:
                    self.assertEqual(client.main(), 1)
                    output.assert_called_once_with(kind.value)
