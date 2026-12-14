"""Small blocking Python API over the local mission service."""
from dataclasses import dataclass
import json
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from .core import FlightError


@dataclass(frozen=True)
class Position:
    x: float
    y: float
    z: float
    yaw: float


@dataclass(frozen=True)
class Marker:
    id: int
    x: float
    y: float
    z: float
    age: float
    frame_id: str
    source: str


@dataclass(frozen=True)
class Photo:
    """A camera frame saved by the service. ``position`` is the drone pose at that
    moment, or None when position was not valid."""
    name: str
    width: int
    height: int
    mime: str
    age: float
    position: object


@dataclass(frozen=True)
class Frame:
    """Latest downward camera frame (Pro level). ``data`` is the encoded image."""
    data: bytes
    mime: str
    seq: int
    age: float
    source: str

    def to_array(self):
        """Decode to a BGR numpy array; needs the ``vision`` extra (numpy + OpenCV)."""
        import numpy
        import cv2
        image = cv2.imdecode(numpy.frombuffer(self.data, numpy.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise FlightError("FRAME_FORMAT", "Frame could not be decoded")
        return image


@dataclass(frozen=True)
class Telemetry:
    """One status snapshot. ``fresh``/``valid`` say whether x, y, z and yaw can be trusted."""
    x: float
    y: float
    z: float
    yaw: float
    battery: float
    armed: bool
    landed: bool
    state: str
    fresh: bool
    valid: bool


class Drone:
    def __init__(self, endpoint=None, token=None, timeout=60.0):
        self.endpoint = (endpoint or os.environ.get("ZYMYR_URL", "http://127.0.0.1:8080")).rstrip("/")
        self.token = token or os.environ.get("ZYMYR_TOKEN", "")
        if not self.token:
            raise FlightError("AUTH", "Set ZYMYR_TOKEN to the issued session credential")
        self.timeout = timeout
        self.session = None
        self.closed = threading.Event()
        self.thread = None
        self.last_command = None
        self.heartbeat_error = None

    def _request(self, action, **payload):
        try:
            body = json.dumps(dict(action=action, session=self.session, **payload), allow_nan=False).encode()
        except (TypeError, ValueError) as exc:
            raise FlightError("INVALID_ARGUMENT", "Arguments must be finite JSON values") from exc
        request = urllib.request.Request(self.endpoint+"/api", data=body,
                  headers={"Authorization":"Bearer "+self.token, "Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                result = json.load(response)
        except urllib.error.HTTPError as exc:
            try:
                failure = json.load(exc)
                raise FlightError(failure["code"], failure["message"]) from exc
            except (ValueError, KeyError):
                raise FlightError("HTTP", str(exc)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise FlightError("CONNECTION", str(exc)) from exc
        return result

    def __enter__(self):
        self.session = self._request("acquire")["session"]
        self.thread = threading.Thread(target=self._heartbeat, daemon=True)
        self.thread.start()
        return self

    def _heartbeat(self):
        while not self.closed.wait(0.4):
            try:
                self._request("heartbeat")
            except FlightError as exc:
                self.heartbeat_error = exc
                return

    def __exit__(self, kind, value, traceback):
        try:
            if self.session:
                if kind:
                    try:
                        self.emergency_stop()
                    except FlightError:
                        pass  # Preserve the original error; the server lease still expires.
                else:
                    status = self._request("status")
                    if status["armed"] or not status["landed"]:
                        self.land()
        finally:
            self.closed.set()
            if self.thread:
                self.thread.join(timeout=3)
            if self.session:
                try:
                    self._request("release")
                except FlightError:
                    pass
                self.session = None

    def _command(self, name, **arguments):
        if not self.session:
            raise FlightError("SESSION", "Use 'with Drone() as drone:'")
        result = self._request("command", name=name, arguments=arguments, request_id=uuid.uuid4().hex)
        self.last_command = result["id"]
        return self.wait_arrival()

    def wait_arrival(self, timeout=None):
        if not self.last_command:
            return None
        deadline = time.monotonic() + (self.timeout if timeout is None else timeout)
        while time.monotonic() < deadline:
            if self.heartbeat_error:
                raise self.heartbeat_error
            result = self._request("result", command_id=self.last_command)
            if result["status"] == "succeeded":
                return self.get_position()
            if result["status"] == "failed":
                raise FlightError(result["error"], "Command interrupted")
            time.sleep(0.05)
        try:
            self.emergency_stop()
        finally:
            raise FlightError("TIMEOUT", "Command timed out; landing requested")

    def takeoff(self, z):
        return self._command("takeoff", z=z)

    def land(self):
        return self._command("land")

    def navigate(self, x, y, z, speed=0.5, frame_id="map"):
        return self._command("navigate", x=x, y=y, z=z, speed=speed, frame_id=frame_id)

    def set_yaw(self, yaw):
        return self._command("set_yaw", yaw=yaw)

    def get_position(self):
        status = self._request("status")
        if not status["telemetry_fresh"] or not status["position_valid"]:
            raise FlightError("POSITION_INVALID", "Position is stale or invalid")
        return Position(**status["position"])

    def get_telemetry(self):
        """Position, battery and flight state without raising on stale data."""
        status = self._request("status")
        p = status["position"]
        return Telemetry(x=p["x"], y=p["y"], z=p["z"], yaw=p["yaw"], battery=status["battery"],
                         armed=bool(status["armed"]), landed=bool(status["landed"]), state=status["state"],
                         fresh=bool(status["telemetry_fresh"]), valid=bool(status["position_valid"]))

    def navigate_relative(self, dx=0.0, dy=0.0, dz=0.0, speed=0.5):
        """Fly by an offset from the current position; the service still checks the cage limits."""
        here = self.get_position()
        return self.navigate(here.x + dx, here.y + dy, here.z + dz, speed=speed)

    def wait(self, seconds):
        """Hover in place for ``seconds`` (at most 30) while the session stays alive."""
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not 0 <= seconds <= 30:
            raise FlightError("WAIT", "seconds must be between 0 and 30")
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.heartbeat_error:
                raise self.heartbeat_error
            time.sleep(min(0.1, max(0.0, end - time.monotonic())))

    def wait_for_marker(self, id, timeout=5.0):
        """Return the marker once the camera sees it, or None after ``timeout`` seconds (at most 30)."""
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 <= timeout <= 30:
            raise FlightError("WAIT", "timeout must be between 0 and 30")
        end = time.monotonic() + timeout
        while True:
            try:
                return self.find_marker(id)
            except FlightError as exc:
                if exc.code != "MARKER_NOT_FOUND":
                    raise
            if time.monotonic() >= end:
                return None
            self.wait(min(0.2, max(0.0, end - time.monotonic())))

    def get_frame(self):
        """Latest camera frame for your own computer vision (Pro level, operator credential).

        Raises VIDEO_UNAVAILABLE or VIDEO_STALE instead of returning an old picture."""
        request = urllib.request.Request(self.endpoint + "/video/frame",
                                         headers={"Authorization": "Bearer " + self.token})
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                return Frame(data=response.read(), mime=response.headers.get("Content-Type", ""),
                             seq=int(response.headers.get("X-Zymyr-Frame-Seq", "0")),
                             age=float(response.headers.get("X-Zymyr-Frame-Age-Ms", "0")) / 1000,
                             source=response.headers.get("X-Zymyr-Frame-Source", ""))
        except urllib.error.HTTPError as exc:
            try:
                failure = json.load(exc)
                raise FlightError(failure["code"], failure["message"]) from exc
            except (ValueError, KeyError):
                raise FlightError("HTTP", str(exc)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise FlightError("CONNECTION", str(exc)) from exc

    def set_led(self, color, effect="solid"):
        return self._request("led", color=color, effect=effect)

    def find_marker(self, id):
        return Marker(**self._request("marker", marker_id=id))

    def photo(self):
        """Save the current camera frame on the service and return its description.

        Fails with PHOTO_STALE or NO_CAMERA_FRAME instead of saving an old image."""
        result = self._request("photo")
        position = result.get("position")
        return Photo(name=result["name"], width=result["width"], height=result["height"],
                     mime=result["mime"], age=result["age"],
                     position=Position(**position) if position else None)

    def lesson_report(self, lesson, language="ru"):
        """Assess current session evidence before leaving the Drone context."""
        return self._request("lesson_report", lesson=lesson, language=language)

    def emergency_stop(self):
        """Request controlled landing; never cut motors in flight."""
        return self._request("stop")
