"""Loopback-only mission API; production remote access requires an authenticated gateway."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import threading
import time
from .core import FlightError, Supervisor
from .mission import compile_mission


def make_server(supervisor, token, port=8080, teacher=None):
    if len(token) < 24:
        raise ValueError("Use a random token with at least 24 characters")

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

        def do_GET(self):
            assets = {"/": ("index.html", "text/html; charset=utf-8"),
                      "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
                      "/editor": ("editor.html", "text/html; charset=utf-8"),
                      "/coach.js": ("coach.js", "text/javascript; charset=utf-8"),
                      "/editor.js": ("editor.js", "text/javascript; charset=utf-8"),
                      "/editor.css": ("editor.css", "text/css; charset=utf-8")}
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
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(content)

        def do_POST(self):
            self.connection.settimeout(3)
            if self.path != "/api":
                return self.respond(404, dict(code="PATH", message="Unknown endpoint"))
            if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer "+token):
                return self.respond(401, dict(code="AUTH", message="Invalid credential"))
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16384:
                    raise FlightError("SIZE", "Request too large or empty")
                data = json.loads(self.rfile.read(length), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
                if not isinstance(data, dict):
                    raise ValueError("Expected an object")
                action = data.get("action")
                session = data.get("session")
                with supervisor.lock:
                    if action == "compile_mission":
                        result = compile_mission(data.get("steps"), supervisor.limits)
                    elif action == "teacher_limits":
                        if teacher is None:
                            raise FlightError("TEACHER_DISABLED", "Teacher mode is not configured")
                        result = teacher.update(supervisor, data.get("password"), data.get("limits"))
                    elif action == "acquire":
                        result = dict(session=supervisor.acquire())
                    elif action == "status":
                        result = supervisor.status()
                    elif action == "stop":
                        supervisor.stop()
                        result = dict(requested=True)
                    elif action == "reset":
                        supervisor.reset()
                        result = dict(reset=True)
                    else:
                        supervisor.owner(session)
                        if action in ("lesson_report", "attempt_report"):
                            t = supervisor.backend.telemetry()
                            supervisor.recording.sample(supervisor.clock(), t, supervisor.limits.telemetry_age, supervisor.latched and supervisor.reason != "LAND_REQUEST", force=True)
                            result = supervisor.recording.report(data.get("lesson"), data.get("language", "ru"),
                                supervisor.state == "LANDED" and not supervisor.command and not t.armed and t.landed and supervisor.reason == "LAND_REQUEST")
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
                        elif action == "led":
                            if data.get("effect", "solid") != "solid":
                                raise FlightError("EFFECT", "Only solid is supported in v0.1")
                            if data.get("color") not in ("red", "green", "blue", "white", "off"):
                                raise ValueError("color")
                            supervisor.backend.led(data["color"])
                            result = dict(requested=True)
                        else:
                            raise FlightError("ACTION", "Unknown action")
                self.respond(200, result)
            except FlightError as exc:
                self.respond(409, dict(code=exc.code, message=str(exc), step_index=getattr(exc, "step_index", None)))
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                self.respond(400, dict(code="INVALID_ARGUMENT", message=str(exc)))
            except Exception:
                supervisor.stop("SERVER_ERROR")
                self.respond(500, dict(code="SERVER_ERROR", message="Mission service failed"))

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=("px4", "test"), default="px4")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--log", default="artifacts/events.json")
    args = parser.parse_args()
    if args.backend == "test":
        from .testing import TestBackend
        backend = TestBackend()
        print("TEST DOUBLE ONLY: no flight dynamics, camera or PX4", flush=True)
    else:
        # Real hardware is deliberately gated until the integration has been accepted.
        if os.environ.get("ZYMYR_SITL") != "1":
            raise SystemExit("PX4 backend currently requires ZYMYR_SITL=1; hardware acceptance pending")
        from zymyr_bridge.backend import PX4Backend
        backend = PX4Backend()
    supervisor = Supervisor(backend)
    from .teacher import TeacherControl
    password = os.environ.pop("ZYMYR_TEACHER_PASSWORD", None)
    teacher = TeacherControl(password) if password else None
    server = make_server(supervisor, os.environ.get("ZYMYR_TOKEN", ""), args.port, teacher)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        while True:
            backend.tick()
            supervisor.tick()
            path = Path(args.log)
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(supervisor.events, indent=2))
            temporary.replace(path)
            time.sleep(0.02)
    finally:
        supervisor.stop("SERVER_EXIT")
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
