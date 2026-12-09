"""In-memory upstream contract simulator; never touches the OS network."""
from enum import Enum

from .backend import BackendError, ErrorKind
from .workflow import STATE, CONNECT, DESTROY, configuration_request
from .mock import FREE_SERVERS


class Scenario(str, Enum):
    SUCCESS = "Valid token"
    MISSING = "Missing token"
    RENEW = "Rejected token, renewal succeeds"
    REJECT = "Rejected token, renewal fails"
    REJECT_TWICE = "Rejected again after renewal"
    TIMEOUT = "Connect timeout after routing"
    CLEANUP_FAIL = "Cleanup fails; recovery required"
    LOST_CLEANUP = "Cleanup reply lost; state clean"
    STATUS_FAIL = "Cleanup status unavailable"
    BUSY = "Existing routed session"
    BAD_CONFIG = "Configuration rejected"
    FORBIDDEN = "Server forbids request"


class SimulatedService:
    def __init__(self, scenario=Scenario.SUCCESS):
        self.scenario = Scenario(scenario)
        self.state = "routed" if self.scenario == Scenario.BUSY else "clean"
        self.server = None
        self.connects = 0
        self.renewals = 0
        self.destroys = 0
        self.calls = []

    def token_check(self):
        self.calls.append("token_check")
        return "missing" if self.scenario == Scenario.MISSING else "present"

    def token_renew(self):
        self.calls.append("token_renew")
        self.renewals += 1
        return "rejected" if self.scenario == Scenario.REJECT else "renewed"

    def request(self, request):
        self.calls.append(request.path)
        if request == STATE:
            if self.scenario == Scenario.STATUS_FAIL and self.destroys == 1:
                raise BackendError(ErrorKind.UNAVAILABLE)
            return 200, {"result": {"code": self.state}}
        if request == DESTROY:
            self.destroys += 1
            if self.scenario == Scenario.CLEANUP_FAIL and self.destroys == 1:
                raise BackendError(ErrorKind.TIMEOUT)
            self.state = "clean"
            if self.scenario == Scenario.LOST_CLEANUP:
                raise BackendError(ErrorKind.TIMEOUT)
            return 200, {"result": {"code": self.state}}
        if request == CONNECT:
            if self.state != "clean" or self.server is None:
                return 200, {"error": {"code": "connect", "message": "bad state"}}
            self.connects += 1
            self.state = "routed"
            if self.scenario in (Scenario.TIMEOUT, Scenario.CLEANUP_FAIL,
                                 Scenario.LOST_CLEANUP, Scenario.STATUS_FAIL):
                raise BackendError(ErrorKind.TIMEOUT)
            if self.scenario == Scenario.FORBIDDEN:
                return 403, {}
            if (self.scenario in (Scenario.RENEW, Scenario.REJECT, Scenario.REJECT_TWICE)
                    and (self.connects == 1 or self.scenario == Scenario.REJECT_TWICE)):
                return 200, {"error": {"code": "connect", "message": "bad HTTP status 401"}}
            self.state = "connected"
            return 200, {"result": {"code": "connected"}}
        for _, server in FREE_SERVERS:
            if request == configuration_request(server):
                if self.scenario == Scenario.BAD_CONFIG:
                    return 400, {}
                self.server = server
                return 200, {"result": True}
        raise BackendError(ErrorKind.PROTOCOL)
