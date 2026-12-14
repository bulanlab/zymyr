"""Loopback-only mission API; production remote access requires an authenticated gateway."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
import time
from .classroom import ClassJournal, progress as class_progress
from .core import FlightError, Supervisor
from .mission import compile_mission
from .sandbox import RUN_ACTIONS, ProgramRunner
from .video import STALE_AFTER

MAX_REQUEST_BYTES = 256 * 1024


def assess(supervisor, lesson, language):
    """Lesson assessment from server-owned evidence of the latest session."""
    t = supervisor.backend.telemetry()
    supervisor.recording.sample(supervisor.clock(), t, supervisor.limits.telemetry_age, supervisor.latched and supervisor.reason != "LAND_REQUEST", force=True)
    return supervisor.recording.report(lesson, language,
        supervisor.state == "LANDED" and not supervisor.command and not t.armed and t.landed and supervisor.reason == "LAND_REQUEST")


def make_server(supervisor, token, port=8080, teacher=None, runner=None, video=None, programs=True, photos=None,
                journal=None):
    """Create the loopback API. ``programs`` enables sandboxed student Python;
    ``video`` is an object with latest()/stats() (see zymyr.video)."""
    if len(token) < 24:
        raise ValueError("Use a random token with at least 24 characters")
    if programs and runner is None:
        runner = ProgramRunner(supervisor)
    if not programs:
        runner = None
    if journal is None:
        journal = ClassJournal()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, status, value):
            data = json.dumps(value, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def master(self):
            return hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer "+token)

        def video_frame(self):
            if not self.master():
                return self.respond(401, dict(code="AUTH", message="Invalid credential"))
            item = video.latest() if video is not None else None
            if item is None:
                return self.respond(503, dict(code="VIDEO_UNAVAILABLE", message="No camera frame available"))
            frame, age = item
            if age > STALE_AFTER:
                return self.respond(503, dict(code="VIDEO_STALE", message="Latest camera frame is too old", age=round(age, 3)))
            self.send_response(200)
            self.send_header("Content-Type", frame.mime)
            self.send_header("Content-Length", str(len(frame.data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Zymyr-Frame-Seq", str(frame.seq))
            self.send_header("X-Zymyr-Frame-Age-Ms", str(round(age * 1000, 1)))
            self.send_header("X-Zymyr-Capture-Age-Known", "1" if frame.capture_age is not None else "0")
            self.send_header("X-Zymyr-Frame-Source", frame.source)
            self.end_headers()
            self.wfile.write(frame.data)

        def photo_file(self, name):
            if not self.master():
                return self.respond(401, dict(code="AUTH", message="Invalid credential"))
            item = photos.read(name) if photos is not None else None
            if item is None:
                return self.respond(404, dict(code="PHOTO_NOT_FOUND", message="Unknown photo"))
            record, data = item
            self.send_response(200)
            self.send_header("Content-Type", record["mime"])
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/video/frame":
                return self.video_frame()
            if self.path.startswith("/photo/"):
                return self.photo_file(self.path[len("/photo/"):])
            assets = {"/": ("index.html", "text/html; charset=utf-8"),
                      "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
                      "/editor": ("editor.html", "text/html; charset=utf-8"),
                      "/coach.js": ("coach.js", "text/javascript; charset=utf-8"),
                      "/editor.js": ("editor.js", "text/javascript; charset=utf-8"),
                      "/editor.css": ("editor.css", "text/css; charset=utf-8"),
                      "/stage.js": ("stage.js", "text/javascript; charset=utf-8"),
                      "/code.js": ("code.js", "text/javascript; charset=utf-8"),
                      "/class.js": ("class.js", "text/javascript; charset=utf-8"),
                      "/tour.js": ("tour.js", "text/javascript; charset=utf-8"),
                      "/teacher": ("teacher.html", "text/html; charset=utf-8"),
                      "/teacher.js": ("teacher.js", "text/javascript; charset=utf-8"),
                      "/teacher.css": ("teacher.css", "text/css; charset=utf-8")}
            for asset in ("blockly_compressed.js", "en.js", "ru.js"):
                assets["/vendor/blockly/" + asset] = ("vendor/blockly/" + asset, "text/javascript; charset=utf-8")
            for asset, mime in (("sprites.png", "image/png"), ("sprites.svg", "image/svg+xml")):
                assets["/vendor/blockly/media/" + asset] = ("vendor/blockly/media/" + asset, mime)
            if self.path not in assets:
                return self.respond(404, dict(code="PATH", message="Unknown endpoint"))
            name, content_type = assets[self.path]
            content = (Path(__file__).parent / "static" / name).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(content)

        def do_POST(self):
            self.connection.settimeout(3)
            if self.path != "/api":
                return self.respond(404, dict(code="PATH", message="Unknown endpoint"))
            run = None
            if not self.master():
                run = runner.run_for_token(self.headers.get("Authorization", "")) if runner else None
                if run is None:
                    return self.respond(401, dict(code="AUTH", message="Invalid credential"))
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_REQUEST_BYTES:
                    raise FlightError("SIZE", "Request too large or empty")
                data = json.loads(self.rfile.read(length), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
                if not isinstance(data, dict):
                    raise ValueError("Expected an object")
                action = data.get("action")
                session = data.get("session")
                if run is not None and action not in RUN_ACTIONS:
                    raise FlightError("PROGRAM_FORBIDDEN", "Student programs cannot use this action")
                if action == "status":
                    # Read-only and frequent (the ground monitor polls it): it takes the
                    # supervisor lock only for the snapshot, not for backend diagnostics.
                    return self.respond(200, supervisor.status())
                if action in ("teacher_limits", "class_roster") and teacher is not None:
                    # Password hashing is slow; never do it while holding the control lock.
                    teacher.verify(data.get("password"))
                with supervisor.lock:
                    if action in ("program_start", "program_status", "program_stop"):
                        if runner is None:
                            raise FlightError("PROGRAM_DISABLED", "Student Python is disabled on this server")
                        if action == "program_start":
                            language = data.get("language", "ru")
                            lesson = data.get("lesson")
                            if lesson is not None and not isinstance(lesson, str):
                                raise ValueError("lesson")
                            result = runner.start(data.get("source"), lesson, language)
                        elif action == "program_stop":
                            result = runner.stop(data.get("run_id"))
                        else:
                            result = runner.status(data.get("run_id"))
                            current = runner.current
                            if (result["state"] not in ("starting", "running") and result["lesson"]
                                    and current.session and supervisor.session is None
                                    and supervisor.recording.session == current.session
                                    and supervisor.state in ("LANDED", "IDLE")):
                                result["assessment"] = assess(supervisor, result["lesson"], current.language)
                                journal.record(current.session, result["lesson"], result["assessment"], "python")
                    elif action == "video_status":
                        result = video.stats() if video is not None else dict(available=False, configured=False)
                    elif action == "compile_mission":
                        result = compile_mission(data.get("steps"), supervisor.limits)
                    elif action == "teacher_limits":
                        if teacher is None:
                            raise FlightError("TEACHER_DISABLED", "Teacher mode is not configured")
                        result = teacher.update(supervisor, data.get("password"), data.get("limits"), verified=True)
                    elif action == "acquire":
                        result = dict(session=supervisor.acquire())
                        journal.bind(result["session"])
                        if run is not None:
                            runner.bind_session(run, result["session"])
                    elif action == "status":
                        result = supervisor.status()
                    elif action == "class_get":
                        result = journal.snapshot(supervisor.session)
                        result["progress"] = class_progress(result)
                    elif action == "class_pilot":
                        result = dict(pilot=journal.set_pilot(data.get("pilot")))
                    elif action == "class_roster":
                        result = dict(roster=journal.set_roster(data.get("roster")))
                    elif action == "stop":
                        supervisor.stop()
                        result = dict(requested=True)
                    elif action == "reset":
                        supervisor.reset()
                        result = dict(reset=True)
                    else:
                        supervisor.owner(session)
                        if action in ("lesson_report", "attempt_report"):
                            result = assess(supervisor, data.get("lesson"), data.get("language", "ru"))
                            journal.record(supervisor.recording.session, data.get("lesson"), result, "blocks")
                            if action == "attempt_report":
                                result = dict(schema_version=1, lesson=data.get("lesson"), assessment=result,
                                    source=type(supervisor.backend).__name__,
                                    evidence=supervisor.recording.export(),
                                    state=supervisor.state, reason=supervisor.reason,
                                    note="Unsigned diagnostic report; not independent flight certification")
                        elif action == "heartbeat":
                            supervisor.keepalive(session)
                            result = dict(alive=True)
                        elif action == "release":
                            supervisor.release(session)
                            result = dict(released=True)
                        elif action == "command":
                            args = data.get("arguments", {})
                            if not isinstance(args, dict):
                                raise ValueError("arguments")
                            result = supervisor.submit(session, data.get("name"), args, data.get("request_id"))
                        elif action == "result":
                            result = supervisor.result(session, data["command_id"])
                        elif action == "marker":
                            marker_id = data["marker_id"]
                            if isinstance(marker_id, bool) or not isinstance(marker_id, int) or not 0 <= marker_id < 50:
                                raise ValueError("marker_id")
                            result = supervisor.backend.marker(marker_id)
                            supervisor.recording.observe(result, supervisor.clock())
                        elif action == "photo":
                            if photos is None:
                                raise FlightError("NO_CAMERA_FRAME", "Photos are not available on this server")
                            status = supervisor.status()
                            position = status.get("position") if status.get("position_valid") and status.get("telemetry_fresh") else None
                            result = photos.take(video, position)
                            supervisor.recording.photo(result, supervisor.clock())
                        elif action == "led":
                            if data.get("effect", "solid") != "solid":
                                raise FlightError("EFFECT", "Only solid is supported in v0.1")
                            if data.get("color") not in ("red", "green", "blue", "white", "off"):
                                raise ValueError("color")
                            supervisor.backend.led(data["color"])
                            result = dict(requested=True)
                        else:
                            raise FlightError("ACTION", "Unknown action")
                journal.flush()  # outside the supervisor lock
                self.respond(200, result)
            except FlightError as exc:
                self.respond(409, dict(code=exc.code, message=str(exc), step_index=getattr(exc, "step_index", None),
                                       line=getattr(exc, "line", None)))
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                self.respond(400, dict(code="INVALID_ARGUMENT", message=str(exc)))
            except Exception:
                supervisor.stop("SERVER_ERROR")
                self.respond(500, dict(code="SERVER_ERROR", message="Mission service failed"))

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.runner = runner
    server.video = video
    server.photos = photos
    if runner is not None:
        runner.endpoint = "http://127.0.0.1:%d" % server.server_port
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=("px4", "test"), default="px4")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--log", default="artifacts/events.json")
    parser.add_argument("--no-student-python", action="store_true",
                        help="Disable sandboxed execution of student Python programs")
    parser.add_argument("--no-video", action="store_true", help="Disable the browser camera view")
    parser.add_argument("--video-dir", default=os.environ.get("ZYMYR_VIDEO_DIR"),
                        help="Directory written by the separate camera process (zymyr_bridge camera)")
    parser.add_argument("--photo-dir", default=os.environ.get("ZYMYR_PHOTO_DIR", "artifacts/photos"),
                        help="Where drone.photo() saves frames (bounded count and size)")
    parser.add_argument("--journal", default=os.environ.get("ZYMYR_JOURNAL", "artifacts/class.json"),
                        help="Class list and attempt history for the teacher page")
    parser.add_argument("--sandbox-user", default=os.environ.get("ZYMYR_SANDBOX_USER"),
                        help="Run student programs as this unprivileged account (service must start as root)")
    args = parser.parse_args()
    video = None
    if args.backend == "test":
        from .testing import TestBackend
        backend = TestBackend()
        print("TEST DOUBLE ONLY: no flight dynamics, camera or PX4", flush=True)
        if not args.no_video:
            from .video import TestCamera
            video = TestCamera(backend)
            print("VIDEO: synthetic test pattern, not a camera", flush=True)
    else:
        # Real hardware is deliberately gated until the integration has been accepted.
        if os.environ.get("ZYMYR_SITL") != "1":
            raise SystemExit("PX4 backend currently requires ZYMYR_SITL=1; hardware acceptance pending")
        from zymyr_bridge.backend import PX4Backend
        backend = PX4Backend()
        if args.video_dir and not args.no_video:
            # Frames are decoded in the separate camera process, never here.
            from .video import FileFrameSource
            video = FileFrameSource(args.video_dir)
            print("VIDEO: reading %s" % args.video_dir, flush=True)
    photos = None
    if video is not None:
        from .video import PhotoStore
        photos = PhotoStore(args.photo_dir)
    supervisor = Supervisor(backend)
    from .teacher import TeacherControl
    password = os.environ.pop("ZYMYR_TEACHER_PASSWORD", None)
    teacher = TeacherControl(password) if password else None
    programs = not args.no_student_python
    runner = None
    if programs:
        if args.sandbox_user:
            from .sandbox import ProgramRunner
            try:
                runner = ProgramRunner(supervisor, user=args.sandbox_user)
            except ValueError as exc:
                raise SystemExit("Student Python sandbox: %s" % exc)
            print("STUDENT PYTHON: separate account %s" % args.sandbox_user, flush=True)
        elif hasattr(os, "geteuid") and os.geteuid() == 0:
            # Never run untrusted student code as root.
            programs = False
            print("STUDENT PYTHON DISABLED: running as root without --sandbox-user", flush=True)
        else:
            print("STUDENT PYTHON: same account as the service (no OS-level isolation)", flush=True)
    server = make_server(supervisor, os.environ.get("ZYMYR_TOKEN", ""), args.port, teacher,
                         runner=runner, video=video, programs=programs, photos=photos,
                         journal=ClassJournal(args.journal))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    halt = threading.Event()
    log = EventLog(supervisor, Path(args.log))
    writer = threading.Thread(target=log.run, args=(halt,), daemon=True)
    writer.start()
    try:
        control_loop(backend, supervisor, halt)
    finally:
        halt.set()
        if server.runner is not None:
            server.runner.shutdown()
        supervisor.stop("SERVER_EXIT")
        server.shutdown()
        server.server_close()
        writer.join(timeout=2)
        log.write()


STALL_REPORT_S = 0.25


class EventLog:
    """Writes the event log from its own thread, so slow disks never delay control ticks.

    The PX4 bridge lands the aircraft if the supervisor has not ticked for 0.5 s; writing
    the whole log inside the control loop every 20 ms let a slow write cause that landing."""

    def __init__(self, supervisor, path, period=0.25):
        self.supervisor, self.path, self.period = supervisor, path, period
        self.written = None

    def write(self):
        with self.supervisor.lock:
            events = list(self.supervisor.events)
        marker = (len(events), id(events[-1]) if events else None)
        if marker == self.written:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(events, indent=2))
        temporary.replace(self.path)
        self.written = marker

    def run(self, halt):
        while not halt.wait(self.period):
            try:
                self.write()
            except OSError as exc:
                print("EVENT LOG WRITE FAILED: %s" % exc, flush=True)


def control_loop(backend, supervisor, halt, period=0.02, clock=time.monotonic):
    """Tick the backend and supervisor; record any iteration slower than STALL_REPORT_S."""
    last_report = -1e9
    previous = None
    while not halt.is_set():
        start = clock()
        gap = 0.0 if previous is None else start - previous
        previous = start
        backend.tick()
        middle = clock()
        supervisor.tick()
        end = clock()
        if max(end - start, gap) > STALL_REPORT_S and end - last_report > 1.0:
            last_report = end
            with supervisor.lock:
                supervisor.event("loop_stall", backend_ms=round((middle - start) * 1000),
                                 supervisor_ms=round((end - middle) * 1000), gap_ms=round(gap * 1000))
        halt.wait(period)


if __name__ == "__main__":
    main()
