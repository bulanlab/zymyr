"""Password-protected limits for a trusted loopback operator, never in flight."""
from dataclasses import replace, asdict
import hashlib
import hmac
import secrets
import time
from .core import FlightError


class TeacherControl:
    def __init__(self, password, clock=time.monotonic):
        if len(password) < 12:
            raise ValueError("Teacher password must contain at least 12 characters")
        self.salt = secrets.token_bytes(16)
        self.digest = self._digest(password)
        self.clock = clock
        self.next_attempt = 0.0

    def _digest(self, password):
        return hashlib.pbkdf2_hmac("sha256", password.encode(), self.salt, 600000)

    def verify(self, password):
        # The server serializes attempts and updates under the supervisor lock.
        if self.clock() < self.next_attempt:
            raise FlightError("TEACHER_RATE_LIMIT", "Wait before retrying")
        self.next_attempt = self.clock() + 1.0
        if not isinstance(password, str) or len(password) > 1024 or not hmac.compare_digest(self.digest, self._digest(password)):
            raise FlightError("TEACHER_AUTH", "Invalid teacher password")

    def update(self, supervisor, password, changes, verified=False):
        # PBKDF2 takes about half a second: callers verify before taking the supervisor
        # lock (verified=True) so the control loop is never held up by it.
        if not verified:
            self.verify(password)
        if not isinstance(changes, dict) or not changes or set(changes) - {"xmin", "xmax", "ymin", "ymax", "height", "speed", "battery_min"}:
            raise FlightError("INVALID_ARGUMENT", "Unsupported limit fields")
        telemetry = supervisor.backend.telemetry()
        supervisor.health(telemetry)
        if supervisor.session or telemetry.armed or not telemetry.landed or supervisor.state not in ("IDLE", "LANDED"):
            raise FlightError("BUSY", "Release control and land before changing limits")
        updated = replace(supervisor.limits, **changes)
        # This profile is constrained by the configured SITL cage and PX4 speeds.
        if updated.xmin < -1.5 or updated.xmax > 1.5 or updated.ymin < -1.5 or updated.ymax > 1.5 or updated.height > 1.5 or updated.speed > 0.5:
            raise FlightError("PROFILE_LIMIT", "Limits exceed the accepted simulation profile")
        updated.point(telemetry.xyz)
        supervisor.limits = updated
        supervisor.event("teacher_limits", limits=asdict(updated))
        return asdict(updated)
