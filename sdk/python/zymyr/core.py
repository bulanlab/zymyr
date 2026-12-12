"""Backend-independent mission state machine. All distances use ENU metres."""
from dataclasses import dataclass
import math
import threading
import time
import uuid


class FlightError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise FlightError("INVALID_ARGUMENT", name)
    return float(value)


@dataclass(frozen=True)
class Limits:
    xmin: float = -1.5
    xmax: float = 1.5
    ymin: float = -1.5
    ymax: float = 1.5
    height: float = 1.5
    speed: float = 0.5
    telemetry_age: float = 0.5
    lease_timeout: float = 2.0
    command_timeout: float = 45.0
    tolerance: float = 0.12
    battery_min: float = 0.25

    def __post_init__(self):
        for key, value in vars(self).items():
            finite(value, key)
        if not (self.xmin < self.xmax and self.ymin < self.ymax):
            raise ValueError("Invalid geofence")
        if any(getattr(self, x) <= 0 for x in ("height", "speed", "telemetry_age", "lease_timeout", "command_timeout", "tolerance")):
            raise ValueError("Limits must be positive")
        if not 0 < self.battery_min <= 1:
            raise ValueError("Invalid battery threshold")

    def point(self, xyz):
        x, y, z = [finite(v, "position") for v in xyz]
        if not (self.xmin <= x <= self.xmax and self.ymin <= y <= self.ymax and 0 <= z <= self.height):
            raise FlightError("GEOFENCE", "Target lies outside the allowed centre-of-aircraft volume")
        return (x, y, z)


@dataclass
class Telemetry:
    xyz: tuple = (0.0, 0.0, 0.0)
    yaw: float = 0.0
    received: float = -math.inf
    valid: bool = False
    battery: float = -1.0
    landed: bool = True
    armed: bool = False
    offboard: bool = False


class Supervisor:
    """Serializes ownership, commands, timeouts and the landing latch."""
    def __init__(self, backend, limits=None, clock=time.monotonic):
        self.backend = backend
        self.limits = limits or Limits()
        self.clock = clock
        self.lock = threading.RLock()
        self.session = None
        self.heartbeat = 0.0
        self.command = None
        self.history = {}
        self.latched = False
        self.reason = None
        self.state = "IDLE"
        self.setpoint = None
        self.yaw = 0.0
        self.last_tick = clock()
        self.stable_since = None
        self.airborne_seen = False
        self.events = []
        from .recording import LessonRecording
        self.recording = LessonRecording()

    def event(self, kind, **data):
        self.recording.command(kind, dict(time=self.clock(), **data))
        self.events.append(dict(time=self.clock(), event=kind, **data))
        self.events = self.events[-4000:]

    def health(self, t):
        if self.clock() - t.received > self.limits.telemetry_age:
            raise FlightError("STALE_TELEMETRY", "Telemetry is not fresh")
        if not t.valid or not all(math.isfinite(v) for v in (*t.xyz, t.yaw)):
            raise FlightError("POSITION_INVALID", "Position estimate is unavailable")
        if not math.isfinite(t.battery) or t.battery < self.limits.battery_min:
            raise FlightError("BATTERY_LOW", "Battery is low or unknown")

    def owner(self, session):
        if not self.session or session != self.session:
            raise FlightError("SESSION", "No matching control session")

    def acquire(self):
        with self.lock:
            t = self.backend.telemetry()
            if self.session or self.latched or self.state != "IDLE" or t.armed or not t.landed:
                raise FlightError("BUSY", "Aircraft is not available")
            self.health(t)
            self.session = uuid.uuid4().hex
            self.heartbeat = self.clock()
            self.recording.begin(self.session)
            self.recording.sample(self.clock(), t, self.limits.telemetry_age, force=True)
            self.event("acquired")
            return self.session

    def keepalive(self, session):
        with self.lock:
            self.owner(session)
            self.heartbeat = self.clock()

    def finish(self, status, error=None):
        if self.command:
            if status == "failed":
                self.recording.invalidate("COMMAND_FAILED")
            self.command.update(status=status, error=error)
            self.history[self.command["id"]] = dict(self.command)
            while len(self.history) > 100:
                self.history.pop(next(iter(self.history)))
            self.event("command_finished", status=status, error=error)
            self.command = None
        self.stable_since = None

    def stop(self, reason="USER_STOP"):
        with self.lock:
            if reason != "LAND_REQUEST":
                self.recording.invalidate("MISSION_INTERRUPTED")
            # Keep the first safety cause (e.g. USER_STOP) when a later event such as
            # closing the session also asks to land; a normal landing may be upgraded.
            if not self.latched or self.reason in (None, "LAND_REQUEST"):
                self.reason = reason
            self.latched = True
            self.finish("failed", reason)
            self.state = "LANDING"
            self.backend.land()
            self.event("landing_requested", reason=reason)

    def release(self, session):
        with self.lock:
            self.owner(session)
            t = self.backend.telemetry()
            if t.armed or not t.landed or self.command:
                self.stop("SESSION_CLOSED")
            self.session = None

    def reset(self):
        with self.lock:
            t = self.backend.telemetry()
            if t.armed or not t.landed or self.clock() - t.received > self.limits.telemetry_age:
                raise FlightError("NOT_LANDED", "Reset requires fresh landed and disarmed telemetry")
            self.session = None
            self.latched = False
            self.reason = None
            self.state = "IDLE"
            self.command = None
            self.setpoint = None
            self.airborne_seen = False
            # An estimator reset seen in flight stops the mission and keeps position
            # invalid. Once the operator resets on the ground (landed, disarmed, fresh
            # telemetry checked above) the estimator may be trusted again.
            clear = getattr(self.backend, "clear_estimator_latch", None)
            if clear is not None:
                clear()

    def submit(self, session, action, arguments, request_id):
        with self.lock:
            self.owner(session)
            if not isinstance(request_id, str) or not 1 <= len(request_id) <= 64:
                raise FlightError("INVALID_ARGUMENT", "request_id")
            key = session + ":" + request_id
            previous = self.history.get(key)
            if previous:
                return dict(previous)
            if self.command and self.command["id"] == key:
                return dict(self.command)
            if action == "land":
                self.stop("LAND_REQUEST")
                self.command = dict(id=key, action=action, status="running", start=self.clock())
                return dict(self.command)
            if self.latched:
                raise FlightError("STOP_LATCHED", "Landing cannot be cancelled by a new command")
            if self.command:
                raise FlightError("BUSY", "Another command is running")
            t = self.backend.telemetry()
            self.health(t)
            if action == "takeoff":
                if t.armed or not t.landed:
                    raise FlightError("ALREADY_FLYING", "Takeoff requires a landed aircraft")
                z = finite(arguments.get("z"), "z")
                if z < 0.3:
                    raise FlightError("INVALID_ARGUMENT", "Takeoff height must be at least 0.3 m")
                target = self.limits.point((t.xyz[0], t.xyz[1], z))
                speed = self.limits.speed
                self.setpoint = t.xyz
                self.yaw = t.yaw
                self.backend.begin(t.xyz, self.yaw)
                self.state = "STARTING"
                self.airborne_seen = False
            elif action in ("navigate", "set_yaw"):
                if self.state != "FLYING" or not t.armed or t.landed:
                    raise FlightError("NOT_FLYING", "Take off before navigation")
                speed = finite(arguments.get("speed", self.limits.speed), "speed")
                if not 0 < speed <= self.limits.speed:
                    raise FlightError("SPEED_LIMIT", "Speed exceeds the permitted range")
                target = t.xyz
                if action == "navigate":
                    target = tuple(finite(arguments.get(k), k) for k in ("x", "y", "z"))
                    frame = arguments.get("frame_id", "map")
                    if frame == "body":
                        x, y, z = target
                        c, s = math.cos(t.yaw), math.sin(t.yaw)
                        target = (t.xyz[0]+c*x-s*y, t.xyz[1]+s*x+c*y, t.xyz[2]+z)
                    elif frame != "map":
                        raise FlightError("FRAME", "Use map or body")
                target = self.limits.point(target)
                new_yaw = finite(arguments.get("yaw", self.yaw), "yaw")
                self.yaw = math.atan2(math.sin(new_yaw), math.cos(new_yaw))
                self.setpoint = t.xyz
            else:
                raise FlightError("ACTION", "Unsupported flight action")
            self.command = dict(id=key, action=action, target=target, speed=speed,
                                status="running", start=self.clock())
            self.event("command_started", action=action, target=target)
            return dict(self.command)

    def tick(self):
        with self.lock:
            now = self.clock()
            dt = max(0.0, min(now - self.last_tick, 0.1))
            self.last_tick = now
            t = self.backend.telemetry()
            if self.session:
                self.recording.sample(now, t, self.limits.telemetry_age, self.latched and self.reason != "LAND_REQUEST")
            if self.state in ("STARTING", "FLYING"):
                try:
                    self.health(t)
                    if now - self.heartbeat > self.limits.lease_timeout:
                        raise FlightError("LEASE_EXPIRED", "Client heartbeat expired")
                    # Allow small estimator noise at floor level, not arbitrary escape.
                    x,y,z = t.xyz
                    if not (self.limits.xmin <= x <= self.limits.xmax and self.limits.ymin <= y <= self.limits.ymax and -0.1 <= z <= self.limits.height + 0.1):
                        raise FlightError("GEOFENCE_BREACH", "Aircraft left the allowed volume")
                    if self.state == "FLYING" and not t.offboard:
                        # RC takeover must not be overwritten by a fresh auto-land request.
                        self.finish("failed", "CONTROL_LOST")
                        self.backend.relinquish()
                        self.state = "TAKEN_OVER"
                        self.latched = True
                        self.reason = "CONTROL_LOST"
                        return
                    if self.command and now-self.command["start"] > self.limits.command_timeout:
                        # Diagnostic only: what kept the arrival check from passing.
                        self.event("command_deadline", position=[round(v, 3) for v in t.xyz],
                                   yaw=round(t.yaw, 3), commanded_yaw=round(self.yaw, 3),
                                   target=list(self.command["target"]), airborne_seen=self.airborne_seen,
                                   landed=t.landed)
                        raise FlightError("TIMEOUT", "Command deadline exceeded")
                except FlightError as exc:
                    self.stop(exc.code)
                    return
                if self.state == "STARTING" and t.armed and t.offboard:
                    self.state = "FLYING"
                if self.state == "FLYING":
                    self.airborne_seen |= not t.landed
                    if self.command:
                        target = self.command["target"]
                        delta = tuple(b-a for a,b in zip(self.setpoint, target))
                        distance = math.sqrt(sum(v*v for v in delta))
                        fraction = min(1.0, self.command["speed"]*dt/distance) if distance else 1.0
                        self.setpoint = tuple(a+fraction*d for a,d in zip(self.setpoint, delta))
                        error = math.dist(t.xyz, target)
                        yaw_error = abs(math.atan2(math.sin(t.yaw-self.yaw), math.cos(t.yaw-self.yaw)))
                        arrived = error <= self.limits.tolerance and yaw_error < 0.15 and self.airborne_seen
                        if arrived:
                            self.stable_since = self.stable_since or now
                            if now-self.stable_since >= 0.5:
                                self.finish("succeeded")
                        else:
                            self.stable_since = None
                    self.backend.setpoint(self.setpoint, self.yaw)
            elif self.state == "LANDING":
                if now-t.received <= self.limits.telemetry_age and t.landed and not t.armed:
                    self.finish("succeeded")
                    self.state = "LANDED"
                else:
                    self.backend.land()

    def status(self):
        with self.lock:
            t = self.backend.telemetry()
            result = dict(state=self.state, latched=self.latched, reason=self.reason,
                        position=dict(x=t.xyz[0], y=t.xyz[1], z=t.xyz[2], yaw=t.yaw),
                        telemetry_fresh=self.clock()-t.received <= self.limits.telemetry_age,
                        position_valid=t.valid, battery=t.battery, landed=t.landed,
                        armed=t.armed, command=dict(self.command) if self.command else None)
        # Diagnostics may query the ROS graph; never do that while holding the lock that
        # the control loop needs every tick.
        diagnostics = getattr(self.backend, "diagnostics", None)
        if diagnostics is not None:
            result["diagnostics"] = diagnostics()
        return result

    def result(self, session, command_id):
        with self.lock:
            self.owner(session)
            if not command_id.startswith(session+":"):
                raise FlightError("SESSION", "Command belongs to another session")
            result = self.command if self.command and self.command["id"] == command_id else self.history.get(command_id)
            if not result:
                raise FlightError("UNKNOWN_COMMAND", "Command result has expired or does not exist")
            return dict(result)
