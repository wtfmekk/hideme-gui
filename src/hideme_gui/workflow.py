"""Offline connection orchestration and v0.9.14 request contract.

No socket transport, subprocess, credentials or system networking here.
The shipped UI supplies only the in-memory simulated service.
"""
from dataclasses import dataclass
from enum import Enum
import json
import logging

from .backend import BackendError, ErrorKind, parse_state
from .mock import FREE_SERVERS


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    body: bytes | None = None


def configuration_request(server):
    if server not in {host for _, host in FREE_SERVERS}:
        raise ValueError("Unknown server")
    # v0.9.14 logs configuration POST bodies. Never put credentials,
    # tokens, arbitrary paths, routing settings or private keys here.
    body = json.dumps({"Rest": {"Host": server + ".hideservers.net"}},
                      separators=(",", ":")).encode()
    return Request("POST", "/configuration", body)


STATE = Request("GET", "/state")
CONNECT = Request("GET", "/connect")
DESTROY = Request("GET", "/destroy")


def decode_reply(request, status, payload):
    """Return only a sanitized state code or a fixed error category."""
    if status != 200:
        kind = {401: ErrorKind.AUTH, 403: ErrorKind.PERMISSION,
                408: ErrorKind.TIMEOUT, 504: ErrorKind.TIMEOUT}.get(status, ErrorKind.REMOTE)
        raise BackendError(kind)
    if not isinstance(payload, dict):
        raise BackendError(ErrorKind.PROTOCOL)
    if "error" in payload:
        error = payload["error"]
        # Tagged upstream returns HTTP 200 with this exact nested error.
        # Do not classify arbitrary error strings or 403 as token rejection.
        if (request == CONNECT and isinstance(error, dict)
                and error.get("code") == "connect"
                and error.get("message") == "bad HTTP status 401"):
            raise BackendError(ErrorKind.AUTH)
        raise BackendError(ErrorKind.REMOTE)
    if request.path == "/configuration":
        if payload.get("result") is not True:
            raise BackendError(ErrorKind.PROTOCOL)
        return "configured"
    return parse_state(payload).code


class Stage(str, Enum):
    IDLE = "Disconnected"
    PREFLIGHT = "Checking service"
    TOKEN = "Checking token"
    CONFIGURE = "Selecting server"
    CONNECT = "Connecting"
    CONNECTED = "Connected"
    CLEANUP = "Removing simulated routes"
    VERIFY = "Verifying cleanup"
    RENEW = "Renewing token once"
    ERROR = "Failed"
    RECOVERY = "Cleanup unconfirmed"


PENDING = frozenset({Stage.PREFLIGHT, Stage.TOKEN, Stage.CONFIGURE,
                     Stage.CONNECT, Stage.CLEANUP, Stage.VERIFY, Stage.RENEW})


class Workflow:
    """One simulated operation per step; stale callbacks are rejected."""
    def __init__(self, service, logger=None):
        self.service = service
        self.logger = logger
        self.stage = Stage.IDLE
        self.detail = "Ready"
        self.generation = 0
        self.server = None
        self.route_state = "unknown"
        self._attempted = False
        self._renewed = False
        self._after_cleanup = "idle"

    def _log(self, level, message, *args):
        if self.logger is not None:
            self.logger.log(level, message, *args)

    def start(self, server):
        if self.stage not in (Stage.IDLE, Stage.ERROR):
            raise BackendError(ErrorKind.INVALID_STATE)
        configuration_request(server)
        self.generation += 1
        self.server = server
        self.detail = "Checking initial state"
        self.route_state = "unknown"
        self._attempted = self._renewed = False
        self._after_cleanup = "idle"
        self.stage = Stage.PREFLIGHT
        self._log(logging.INFO, "Connect simulation started; server=%s", self.server)
        return self.generation

    def _request(self, request):
        # Only fixed operation names; never log a request body or raw response.
        operation = {
            "/state": "GET /state", "/configuration": "POST /configuration",
            "/connect": "GET /connect", "/destroy": "GET /destroy",
        }.get(request.path, "unknown operation")
        self._log(logging.INFO, "Request: %s", operation)
        try:
            status, payload = self.service.request(request)
            result = decode_reply(request, status, payload)
        except BackendError as exc:
            self._log(logging.WARNING, "%s failed: %s", operation, exc.kind.value)
            raise
        self._log(logging.INFO, "Response: %s -> %s", operation, result)
        return result

    def _error(self, message):
        self.detail = message
        self.stage = Stage.ERROR
        self._log(logging.WARNING, "Simulation failed: %s", message)

    def _cleanup(self, after, message):
        self.detail = message
        self._after_cleanup = after
        self.route_state = "unknown"
        self.stage = Stage.CLEANUP
        self._log(logging.INFO, "Cleanup scheduled; next=%s; reason=%s", after, message)

    def stop(self):
        """Cancel a simulation or disconnect; no stale timer can complete it."""
        if self.stage not in PENDING | {Stage.CONNECTED, Stage.RECOVERY}:
            raise BackendError(ErrorKind.INVALID_STATE)
        self.generation += 1
        self._log(logging.INFO, "Stop requested; stage=%s", self.stage.name)
        if self._attempted:
            self._cleanup("idle", "Cancellation/disconnection requested")
        else:
            # No tunnel request issued by this workflow. Never destroy an
            # externally owned session or claim a previously unknown state.
            self.stage = Stage.IDLE
            self.detail = "Simulation stopped before tunnel request"
            self._log(logging.INFO, "Stopped before tunnel request; no cleanup needed")
        return self.generation

    def step(self, generation):
        if generation != self.generation or self.stage not in PENDING:
            return False
        stage = self.stage
        self._log(logging.INFO, "Stage: %s", stage.name)
        try:
            if stage == Stage.PREFLIGHT:
                self.route_state = self._request(STATE)
                if self.route_state != "clean":
                    self._error("Service not clean; refusing to change existing state")
                else:
                    self.stage = Stage.TOKEN
            elif stage == Stage.TOKEN:
                present = self.service.token_check() == "present"
                self._log(logging.INFO, "Token readiness: %s", "present (unverified)" if present else "unavailable")
                if not present:
                    self._error("No usable token; initial provisioning unavailable")
                else:
                    self.stage = Stage.CONFIGURE
            elif stage == Stage.CONFIGURE:
                self._request(configuration_request(self.server))
                self.stage = Stage.CONNECT
            elif stage == Stage.CONNECT:
                # A lost response can leave routing installed. Mark the attempt
                # before sending, and clean up even if the response is missing.
                self._attempted = True
                self.route_state = "unknown"
                state = self._request(CONNECT)
                if state != "connected":
                    raise BackendError(ErrorKind.PROTOCOL)
                self.route_state = state
                self.stage = Stage.CONNECTED
                self.detail = "Simulated server accepted token"
            elif stage == Stage.CLEANUP:
                # v0.9.14 disconnect leaves routed; destroy removes setup.
                self._request(DESTROY)
                self.stage = Stage.VERIFY
            elif stage == Stage.VERIFY:
                self.route_state = self._request(STATE)
                if self.route_state != "clean":
                    self.stage = Stage.RECOVERY
                    self.detail = "Cleanup not confirmed; retry cleanup"
                else:
                    self._attempted = False
                    after = self._after_cleanup
                    if after == "renew":
                        self.stage = Stage.RENEW
                    elif after == "error":
                        self.stage = Stage.ERROR
                    else:
                        self.stage = Stage.IDLE
                        self.detail = "Simulated cleanup confirmed"
            elif stage == Stage.RENEW:
                self._renewed = True
                renewed = self.service.token_renew() == "renewed"
                self._log(logging.INFO if renewed else logging.WARNING,
                          "Token renewal: %s", "accepted" if renewed else "rejected or unavailable")
                if renewed:
                    self.stage = Stage.PREFLIGHT
                    self.detail = "Simulated renewal accepted; retrying once"
                else:
                    self._error("Token renewal rejected or unavailable")
        except BackendError as exc:
            if stage == Stage.CONNECT:
                retry = exc.kind == ErrorKind.AUTH and not self._renewed
                self._cleanup("renew" if retry else "error", exc.kind.value)
            elif stage == Stage.CLEANUP:
                # Request may have executed despite a lost reply. Verify once.
                self.stage = Stage.VERIFY
                self.detail = "Cleanup response failed; checking state"
            elif stage == Stage.VERIFY:
                self.route_state = "unknown"
                self.stage = Stage.RECOVERY
                self.detail = "Cleanup not confirmed; retry cleanup"
            else:
                self._error(exc.kind.value)
        level = logging.WARNING if self.stage in (Stage.ERROR, Stage.RECOVERY) else logging.INFO
        self._log(level, "Transition: %s -> %s; routing=%s", stage.name, self.stage.name, self.route_state)
        if self.stage in (Stage.CONNECTED, Stage.IDLE, Stage.RECOVERY):
            self._log(level, "%s", self.detail)
        return True
