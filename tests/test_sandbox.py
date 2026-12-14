"""Student Python sandbox: static policy, in-process guard, resource limits and
HTTP integration. All flights here use the explicit kinematic TestBackend; none
of this is evidence of PX4/Gazebo or hardware behaviour."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
import pytest
from zymyr.core import Supervisor
from zymyr.mission import compile_mission
from zymyr.sandbox import ProgramRejected, ProgramRunner, RunLimits, check_source
from zymyr.server import make_server
from zymyr.testing import TestBackend

ROOT = Path(__file__).resolve().parents[1]
POSIX = os.name == "posix"
LINUX = sys.platform.startswith("linux")


class StaticPolicyTests(unittest.TestCase):
    def rejected(self, source, fragment=None, line=None):
        with self.assertRaises(ProgramRejected, msg=source) as error:
            check_source(source)
        if fragment:
            self.assertIn(fragment, str(error.exception))
        if line:
            self.assertEqual(error.exception.line, line)
        self.assertEqual(error.exception.code, "PROGRAM_REJECTED")

    def test_allowed_program(self):
        check_source("import math, time\nfrom zymyr import Drone, FlightError\n"
                     "for _ in range(3):\n    print(f'{math.pi:.2f}')\n"
                     "if __name__ == '__main__':\n    pass\n")

    def test_imports_outside_allow_list(self):
        for source in ("import os", "import subprocess", "import socket", "import ctypes",
                       "import zymyr.client", "from zymyr.client import Drone", "from . import x",
                       "import rclpy", "from zymyr import *", "import importlib"):
            self.rejected(source)

    def test_introspection_escapes(self):
        for source in ("().__class__", "__builtins__", "__import__('os')", "x.__globals__",
                       "'{0.__class__}'.format(1)", "'{a}'.format_map({})", "g.gi_frame",
                       "f.f_globals", "int.mro()", "from zymyr import _private",
                       "def __init__(self): pass", "lambda __x: 1", "drone._request('reset')",
                       "e.tb_frame", "__name__ = 'x'"):
            self.rejected(source)

    def test_format_hint_and_line(self):
        self.rejected("x = 1\ny = '{}'.format(x)\n", "f-string", 2)

    def test_syntax_error_line(self):
        self.rejected("x = 1\nif x\n", "Syntax error", 2)

    def test_size_limit(self):
        self.rejected("x = 1\n" * 7000, "KiB")

    def test_deep_nesting(self):
        self.rejected("x = " + "(" * 5000 + ")" * 5000)

    def test_lesson_starters_and_self_contained_examples_pass(self):
        for path in sorted(ROOT.glob("lessons/*/starter.py")) + [ROOT / "examples/square.py", ROOT / "examples/takeoff_land.py"]:
            check_source(path.read_text(encoding="utf-8"))

    def test_every_lesson_text_explains_the_editor_run(self):
        for path in sorted(ROOT.glob("lessons/*/lesson.*.md")):
            text = path.read_text(encoding="utf-8")
            self.assertIn("/editor", text, path)
            for module in ("zymyr", "math", "time", "random"):
                self.assertIn(f"`{module}`", text, path)

    def test_blockly_generated_python_passes(self):
        steps = [dict(action="takeoff", z=.8), dict(action="set_led", color="blue"),
                 dict(action="navigate", x=.6, y=0, z=.8, speed=.3), dict(action="find_marker", id=1),
                 dict(action="set_yaw", yaw=.5), dict(action="land")]
        check_source(compile_mission(steps)["python"])

    def test_cli_check(self):
        result = subprocess.run([sys.executable, "-m", "zymyr.sandbox", "check",
                                 str(ROOT / "examples/square.py"), str(ROOT / "examples/find_marker.py")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("square.py: OK", result.stdout)
        self.assertIn("examples.marker_route", result.stdout)


GUARD_HARNESS = r'''
import os, sys, socket, sysconfig, json, subprocess
import encodings.idna  # pre-loaded exactly as zymyr._sandbox_child does
sys.path.insert(0, sys.argv[1])
from zymyr._sandbox_child import install_guard
listener = socket.socket(); listener.bind(("127.0.0.1", 0)); listener.listen(1)
port = listener.getsockname()[1]
code = compile("pass", "<student>", "exec")
roots = {sysconfig.get_paths()[k] for k in ("stdlib", "purelib")}
install_guard("127.0.0.1", port, code, roots)
results = {}
def attempt(name, fn):
    try:
        fn(); results[name] = "allowed"
    except PermissionError:
        results[name] = "blocked"
    except Exception as exc:
        results[name] = "error:" + type(exc).__name__
attempt("system", lambda: os.system("true"))
attempt("popen", lambda: subprocess.Popen(["true"]))
attempt("fork", lambda: os.fork())
attempt("write", lambda: open("x.txt", "w"))
attempt("read_outside", lambda: open("/etc/hostname").read())
attempt("read_stdlib", lambda: open(os.__file__).read(10))
attempt("udp", lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
attempt("unix", lambda: socket.socket(socket.AF_UNIX, socket.SOCK_STREAM))
attempt("connect_other", lambda: socket.create_connection(("127.0.0.1", 22), timeout=1))
attempt("dns", lambda: socket.getaddrinfo("example.com", 80))
attempt("connect_service", lambda: socket.create_connection(("127.0.0.1", port), timeout=1).close())
attempt("exec", lambda: exec("1"))
attempt("compile", lambda: compile("1", "x", "eval"))
attempt("import_new", lambda: __import__("ctypes"))
attempt("listdir", lambda: os.listdir("/"))
attempt("remove", lambda: os.remove("/tmp/nothing"))
attempt("rebind", lambda: socket.socket().bind(("0.0.0.0", 0)))
print(json.dumps(results))
'''


@pytest.mark.skipif(not POSIX, reason="POSIX process model")
class GuardTests(unittest.TestCase):
    def test_audit_hook_blocks_escapes(self):
        package_root = str(Path(__import__("zymyr").__file__).resolve().parents[1])
        out = subprocess.run([sys.executable, "-I", "-c", GUARD_HARNESS, package_root],
                             capture_output=True, text=True, timeout=30, cwd="/tmp")
        results = json.loads(out.stdout.strip().splitlines()[-1])
        for name in ("system", "popen", "fork", "write", "read_outside", "udp", "unix", "connect_other",
                     "dns", "exec", "compile", "import_new", "listdir", "remove", "rebind"):
            self.assertEqual(results[name], "blocked", name)
        self.assertEqual(results["read_stdlib"], "allowed")
        # The only permitted destination is the mission service endpoint.
        self.assertEqual(results["connect_service"], "allowed")


class ServerHarness:
    def __init__(self, limits=None, video=None, programs=True, user=None, photos=None, teacher=None):
        self.backend = TestBackend()
        self.supervisor = Supervisor(self.backend)
        self.token = "test-only-credential-not-for-deployment"
        runner = ProgramRunner(self.supervisor, limits, user=user) if (limits or user) else None
        self.server = make_server(self.supervisor, self.token, 0, teacher, runner=runner, video=video,
                                  programs=programs, photos=photos)
        self.url = "http://127.0.0.1:%d" % self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.halt = threading.Event()

        def update():
            while not self.halt.wait(.02):
                self.backend.tick()
                self.supervisor.tick()
        self.worker = threading.Thread(target=update, daemon=True)
        self.worker.start()

    def api(self, action, token=None, **payload):
        request = urllib.request.Request(self.url + "/api", data=json.dumps(dict(action=action, **payload)).encode(),
                                         headers={"Authorization": "Bearer " + (token or self.token)})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def run(self, source, timeout=60, **payload):
        status, started = self.api("program_start", source=source, **payload)
        assert status == 200, started
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            _, result = self.api("program_status", run_id=started["run_id"])
            if result["state"] not in ("starting", "running"):
                return result
            time.sleep(.1)
        raise AssertionError("program did not finish")

    def wait_landed(self, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.supervisor.state == "LANDED" and not self.backend.t.armed:
                return True
            time.sleep(.05)
        return False

    def close(self):
        if self.server.runner:
            self.server.runner.shutdown()
        self.halt.set()
        self.worker.join()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


@pytest.mark.skipif(not POSIX, reason="POSIX process model")
class ProgramRunTests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness()

    def tearDown(self):
        self.h.close()

    def test_example_flies_and_lesson_is_assessed(self):
        result = self.h.run((ROOT / "examples/takeoff_land.py").read_text(), lesson="01_first_takeoff", language="en")
        self.assertEqual((result["state"], result["reason"]), ("finished", "COMPLETED"), result)
        self.assertEqual(result["assessment"]["status"], "passed")
        self.assertEqual(self.h.backend.color, "green")
        self.assertIsNone(self.h.supervisor.session)

    def test_square_example(self):
        result = self.h.run((ROOT / "examples/square.py").read_text(), timeout=90, lesson="02_square")
        self.assertEqual(result["reason"], "COMPLETED", result)
        self.assertEqual(result["assessment"]["status"], "passed", result["assessment"])

    def test_self_contained_marker_lesson(self):
        """The search pattern described in lessons/03_find_marker/lesson.*.md."""
        source = (
            "from zymyr import Drone, FlightError\n"
            "with Drone() as drone:\n"
            "    drone.takeoff(0.8)\n"
            "    found = None\n"
            "    for x, y in [(0, 0), (0.6, 0), (0.6, 0.6)]:\n"
            "        drone.navigate(x, y, 0.8, speed=0.3)\n"
            "        try:\n"
            "            found = drone.find_marker(1)\n"
            "            break\n"
            "        except FlightError as exc:\n"
            "            if exc.code != 'MARKER_NOT_FOUND':\n"
            "                raise\n"
            "    drone.navigate(found.x, found.y, 0.8, speed=0.2)\n"
            "    print(drone.find_marker(1).source)\n"
            "    drone.set_led('green')\n"
            "    drone.land()\n")
        result = self.h.run(source, timeout=90, lesson="03_find_marker")
        self.assertEqual(result["reason"], "COMPLETED", result)
        self.assertIn("test_fixture", result["output"])
        self.assertEqual(result["assessment"]["status"], "passed", result["assessment"])

    def test_blockly_python_runs_unchanged(self):
        steps = [dict(action="takeoff", z=.5), dict(action="set_led", color="blue"), dict(action="land")]
        result = self.h.run(compile_mission(steps)["python"])
        self.assertEqual(result["reason"], "COMPLETED", result)
        self.assertEqual(self.h.backend.color, "blue")

    def test_output_and_student_error_line(self):
        source = "from zymyr import Drone\nprint('hello')\nwith Drone() as drone:\n    drone.takeoff(0.5)\n    drone.navigate(9, 0, 0.5)\n"
        result = self.h.run(source)
        self.assertEqual(result["reason"], "EXCEPTION")
        self.assertIn("hello", result["output"])
        self.assertEqual(result["error"]["code"], "GEOFENCE")
        self.assertEqual(result["error"]["line"], 5)
        self.assertNotIn(self.h.token, result["output"])
        self.assertTrue(self.h.wait_landed())

    def test_removed_builtins(self):
        for source in ("open('/etc/passwd')", "eval('1')", "getattr(1, 'real')", "input()"):
            result = self.h.run(source)
            self.assertEqual(result["error"]["type"], "NameError", source)

    def test_static_rejection_is_reported_with_line(self):
        status, result = self.h.api("program_start", source="x = 1\nimport os\n")
        self.assertEqual((status, result["code"], result["line"]), (409, "PROGRAM_REJECTED", 2))

    def test_run_credential_is_scoped_and_revoked(self):
        status, started = self.h.api("program_start", source="import time\ntime.sleep(30)\n")
        run_token = self.h.server.runner.current.token
        self.assertNotEqual(run_token, self.h.token)
        for action in ("reset", "teacher_limits", "program_start", "program_stop", "video_status", "attempt_report"):
            status, result = self.h.api(action, token=run_token)
            self.assertEqual((status, result["code"]), (409, "PROGRAM_FORBIDDEN"), action)
        status, _ = self.h.api("status", token=run_token)
        self.assertEqual(status, 200)
        status, result = self.h.api("program_start", source="pass")
        self.assertEqual(result["code"], "PROGRAM_BUSY")
        self.h.api("program_stop", run_id=started["run_id"])
        deadline = time.monotonic() + 10
        while self.h.api("program_status")[1]["state"] == "running" and time.monotonic() < deadline:
            time.sleep(.1)
        status, result = self.h.api("status", token=run_token)
        self.assertEqual((status, result["code"]), (401, "AUTH"))

    def test_stop_lands_a_flying_program(self):
        source = "import time\nfrom zymyr import Drone\nwith Drone() as drone:\n    drone.takeoff(0.6)\n    time.sleep(60)\n"
        status, started = self.h.api("program_start", source=source)
        deadline = time.monotonic() + 20
        while self.h.supervisor.state != "FLYING" or self.h.supervisor.command:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.05)
        _, result = self.h.api("program_stop", run_id=started["run_id"])
        deadline = time.monotonic() + 10
        while result["state"] == "running" and time.monotonic() < deadline:
            time.sleep(.1)
            _, result = self.h.api("program_status")
        self.assertEqual((result["state"], result["reason"]), ("stopped", "STOPPED"))
        self.assertEqual(self.h.supervisor.reason, "PROGRAM_STOPPED")
        self.assertIsNone(self.h.supervisor.session)
        self.assertTrue(self.h.wait_landed())

    def test_disabled(self):
        self.h.close()
        self.h = ServerHarness(programs=False)
        status, result = self.h.api("program_start", source="pass")
        self.assertEqual(result["code"], "PROGRAM_DISABLED")


@pytest.mark.skipif(not POSIX, reason="POSIX resource limits")
class ResourceLimitTests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness(RunLimits(wall_seconds=4, cpu_seconds=1, memory_bytes=256 * 1024 ** 2, output_bytes=2048))

    def tearDown(self):
        self.h.close()

    def test_cpu_limit(self):
        result = self.h.run("while True:\n    pass\n", timeout=20)
        self.assertEqual(result["reason"], "CPU_LIMIT", result)
        self.assertLess(result["elapsed"], 4)

    def test_wall_clock_limit(self):
        result = self.h.run("import time\ntime.sleep(60)\n", timeout=20)
        self.assertEqual(result["reason"], "WALL_TIMEOUT")
        self.assertLess(result["elapsed"], 6)

    @pytest.mark.skipif(not LINUX, reason="RLIMIT_AS is not enforced on macOS")
    def test_memory_limit(self):
        result = self.h.run("x = bytearray(1024 ** 3)\n", timeout=20)
        self.assertEqual(result["reason"], "MEMORY_LIMIT", result)

    def test_output_cap(self):
        result = self.h.run("for i in range(100000):\n    print('spam', i)\n", timeout=20)
        self.assertTrue(result["truncated"])
        self.assertLessEqual(len(result["output"].encode()), 2048)

    def test_no_file_creation_and_limits_reported(self):
        result = self.h.run("pass")
        self.assertEqual(result["reason"], "COMPLETED")
        applied = result["limits_applied"]
        self.assertEqual(applied["RLIMIT_FSIZE"], [0, 0])
        self.assertEqual(applied["RLIMIT_CPU"][0], 1)
