"""Resource-limited execution of untrusted student Python programs.

Layers, from outermost:
  1. A separate OS process in its own session with an empty working directory,
     a minimal environment and ``python -I`` (no user site, no PYTHON* variables).
  2. Kernel resource limits applied before student code: CPU seconds, address
     space, open files, no file creation (RLIMIT_FSIZE=0), no core dumps.
  3. A wall-clock deadline and a bounded output buffer enforced by the parent.
  4. A static AST policy (``check_source``) rejecting imports outside the
     allow-list, double-underscore names, private/introspective attributes and
     ``str.format``.
  5. Restricted builtins and a PEP 578 audit hook in the child blocking
     process creation, file writes, file reads outside the Python installation,
     non-loopback sockets, UDP/DDS traffic, ctypes and dynamic code execution.

The child gets a run-scoped credential that can only drive the mission API
through the supervisor (no reset, teacher limits, video or nested programs).
Optional OS layer: with ``user=`` (``zymyr-server --sandbox-user``) the child
runs as a dedicated unprivileged account without supplementary groups and with
a per-user process limit; image/sandbox/zymyr-sandbox.nft then restricts that
account's network traffic to the mission service in the kernel. Without it,
the Python layers above are defence in depth, NOT an OS security boundary.
See docs/STUDENT_PYTHON_VIDEO.ru.md.
"""
import ast
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import pwd
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from .core import FlightError

ALLOWED_MODULES = ("math", "random", "time", "zymyr")
ALLOWED_DUNDER_NAMES = ("__name__",)
BLOCKED_ATTRIBUTES = frozenset((
    "format", "format_map", "mro",
    "gi_frame", "gi_code", "gi_yieldfrom", "cr_frame", "cr_code", "cr_await",
    "ag_frame", "ag_code", "ag_await",
    "f_globals", "f_locals", "f_builtins", "f_back", "f_code", "f_trace",
    "tb_frame", "tb_next", "co_code", "co_consts", "func_globals",
))
REMOVED_BUILTINS = frozenset((
    "open", "exec", "eval", "compile", "input", "breakpoint", "globals",
    "locals", "vars", "getattr", "setattr", "delattr", "dir", "help",
    "memoryview", "__import__", "exit", "quit", "copyright", "credits",
    "license", "__loader__", "__spec__",
))
MAX_SOURCE_BYTES = 32 * 1024
MAX_AST_NODES = 20000
STUDENT_FILENAME = "<student>"


class ProgramRejected(FlightError):
    def __init__(self, message, line=None):
        super().__init__("PROGRAM_REJECTED", message)
        self.line = line


class _Policy(ast.NodeVisitor):
    def __init__(self):
        self.count = 0

    def generic_visit(self, node):
        self.count += 1
        if self.count > MAX_AST_NODES:
            raise ProgramRejected("Program is too large")
        super().generic_visit(node)

    def fail(self, node, message):
        raise ProgramRejected(message, getattr(node, "lineno", None))

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name not in ALLOWED_MODULES:
                self.fail(node, f"Module '{alias.name}' is not available; allowed: {', '.join(ALLOWED_MODULES)}")
            self.check_name(node, alias.asname)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.level or node.module not in ALLOWED_MODULES:
            self.fail(node, f"Module '{node.module}' is not available; allowed: {', '.join(ALLOWED_MODULES)}")
        for alias in node.names:
            if alias.name == "*":
                self.fail(node, "Import names explicitly instead of '*'")
            if alias.name.startswith("_"):
                self.fail(node, f"Private name '{alias.name}' is not available")
            self.check_name(node, alias.asname)
        self.generic_visit(node)

    def check_name(self, node, name):
        if name and name.startswith("__") and name not in ALLOWED_DUNDER_NAMES:
            self.fail(node, f"Names starting with '__' are not available: {name}")

    def visit_Name(self, node):
        if node.id.startswith("__") and not (node.id in ALLOWED_DUNDER_NAMES and isinstance(node.ctx, ast.Load)):
            self.fail(node, f"Names starting with '__' are not available: {node.id}")
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if node.attr.startswith("_") or node.attr in BLOCKED_ATTRIBUTES:
            hint = " Use an f-string instead." if node.attr in ("format", "format_map") else ""
            self.fail(node, f"Attribute '{node.attr}' is not available.{hint}")
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self.check_name(node, node.name)
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_arg(self, node):
        self.check_name(node, node.arg)
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        self.check_name(node, node.name)
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        self.check_name(node, node.name)
        self.generic_visit(node)

    def visit_keyword(self, node):
        self.check_name(node, node.arg)
        self.generic_visit(node)


def check_source(source):
    """Validate student source; return the parsed module or raise ProgramRejected."""
    if not isinstance(source, str):
        raise ProgramRejected("Program must be text")
    if len(source.encode("utf-8", "surrogatepass")) > MAX_SOURCE_BYTES:
        raise ProgramRejected(f"Program exceeds {MAX_SOURCE_BYTES // 1024} KiB")
    if "\x00" in source:
        raise ProgramRejected("Program contains a NUL character")
    try:
        tree = ast.parse(source, STUDENT_FILENAME)
    except SyntaxError as exc:
        raise ProgramRejected(f"Syntax error: {exc.msg}", exc.lineno) from None
    except (RecursionError, MemoryError, ValueError):
        raise ProgramRejected("Program is too deeply nested") from None
    try:
        _Policy().visit(tree)
    except RecursionError:
        raise ProgramRejected("Program is too deeply nested") from None
    return tree


@dataclass(frozen=True)
class RunLimits:
    wall_seconds: float = 300.0
    cpu_seconds: int = 20
    memory_bytes: int = 768 * 1024 * 1024
    output_bytes: int = 64 * 1024
    open_files: int = 64

    def __post_init__(self):
        if not (0 < self.wall_seconds <= 3600 and 1 <= self.cpu_seconds <= 600
                and 64 * 1024 * 1024 <= self.memory_bytes <= 8 * 1024 ** 3
                and 1024 <= self.output_bytes <= 1024 * 1024 and 16 <= self.open_files <= 1024):
            raise ValueError("Invalid program limits")


# Actions a running student program may perform with its run credential.
RUN_ACTIONS = frozenset(("acquire", "heartbeat", "release", "command", "result", "status",
                         "stop", "marker", "led", "photo", "lesson_report", "compile_mission"))


class ProgramRun:
    def __init__(self, source, limits, lesson=None, language="ru"):
        self.id = uuid.uuid4().hex
        self.token = secrets.token_urlsafe(32)
        self.source = source
        self.limits = limits
        self.lesson = lesson
        self.language = language
        self.state = "starting"
        self.started = time.monotonic()
        self.finished = None
        self.returncode = None
        self.reason = None
        self.error = None
        self.output = bytearray()
        self.truncated = False
        self.session = None
        self.applied = None
        self.identity = None
        self.process = None
        self.workdir = None
        self.lock = threading.Lock()

    def snapshot(self):
        with self.lock:
            end = self.finished if self.finished is not None else time.monotonic()
            return dict(run_id=self.id, state=self.state, reason=self.reason, returncode=self.returncode,
                        error=self.error, output=self.output.decode("utf-8", "replace"),
                        truncated=self.truncated, elapsed=round(end - self.started, 3),
                        limits=asdict(self.limits), limits_applied=self.applied,
                        identity=self.identity, lesson=self.lesson)


class ProgramRunner:
    """Runs at most one student program at a time against one supervisor."""

    # Per-user process/thread cap when a dedicated account is used. The SDK
    # needs the main thread plus a heartbeat thread; this stops fork bombs.
    DEDICATED_NPROC = 32

    def __init__(self, supervisor, limits=None, python=None, user=None):
        self.supervisor = supervisor
        self.limits = limits or RunLimits()
        self.python = python or sys.executable
        self.endpoint = None
        self.current = None
        self.lock = threading.RLock()
        self.account = None
        if user is not None:
            try:
                entry = pwd.getpwnam(user) if isinstance(user, str) else pwd.getpwuid(int(user))
            except (KeyError, ValueError):
                raise ValueError("Unknown sandbox user: %s" % user) from None
            if entry.pw_uid == 0 or entry.pw_gid == 0:
                raise ValueError("The sandbox user must not be root or in the root group")
            self.account = entry
            self._probe()

    def _probe(self):
        """Fail closed at startup if the account cannot be used or cannot read the SDK."""
        package_root = str(Path(__file__).resolve().parent.parent)
        try:
            result = subprocess.run(
                [self.python, "-I", "-c", "import sys;sys.path.insert(0,sys.argv[1]);import zymyr._sandbox_child",
                 package_root], user=self.account.pw_uid, group=self.account.pw_gid, extra_groups=[],
                cwd="/", env={"PATH": "/usr/bin:/bin"}, capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Cannot start programs as %s (needs root or CAP_SETUID/CAP_SETGID): %s"
                             % (self.account.pw_name, exc)) from None
        if result.returncode != 0:
            raise ValueError("Sandbox user %s cannot load the SDK: %s" % (
                self.account.pw_name, result.stderr.decode(errors="replace").strip()[-300:]))

    # -- credential checks used by the HTTP server --------------------------
    def run_for_token(self, header):
        with self.lock:
            run = self.current
            if run and run.state in ("starting", "running") and secrets.compare_digest(header, "Bearer " + run.token):
                return run
        return None

    def bind_session(self, run, session):
        with run.lock:
            run.session = session

    # -- lifecycle -----------------------------------------------------------
    def start(self, source, lesson=None, language="ru"):
        if self.endpoint is None:
            raise FlightError("PROGRAM_DISABLED", "Program runner has no mission endpoint")
        check_source(source)
        with self.lock:
            if self.current and self.current.state in ("starting", "running"):
                raise FlightError("PROGRAM_BUSY", "Another program is running")
            if self.supervisor.session:
                raise FlightError("BUSY", "Aircraft is controlled by another session")
            run = ProgramRun(source, self.limits, lesson, language)
            self.current = run
        run.workdir = tempfile.mkdtemp(prefix="zymyr-run-")
        identity = {}
        if self.account:
            os.chown(run.workdir, self.account.pw_uid, self.account.pw_gid)
            identity = dict(user=self.account.pw_uid, group=self.account.pw_gid, extra_groups=[])
        package_root = str(Path(__file__).resolve().parent.parent)
        bootstrap = ("import sys;sys.path.insert(0,sys.argv[1]);"
                     "from zymyr._sandbox_child import main;main()")
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "MALLOC_ARENA_MAX": "2"}
        read_fd, write_fd = os.pipe()
        try:
            run.process = subprocess.Popen(
                [self.python, "-I", "-X", "utf8", "-c", bootstrap, package_root, str(write_fd)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                cwd=run.workdir, env=env, start_new_session=True, pass_fds=(write_fd,),
                close_fds=True, **identity)
        except OSError as exc:
            os.close(read_fd)
            os.close(write_fd)
            self._finish(run, "failed", "SPAWN_FAILED", None, dict(type="OSError", message=str(exc)))
            raise FlightError("PROGRAM_SPAWN", "Could not start the program process") from exc
        os.close(write_fd)
        config = dict(source=source, endpoint=self.endpoint, token=run.token,
                      limits=dict(asdict(self.limits), nproc=self.DEDICATED_NPROC if self.account else None))
        try:
            run.process.stdin.write(json.dumps(config).encode())
            run.process.stdin.close()
        except OSError:
            pass
        with run.lock:
            run.state = "running"
        threading.Thread(target=self._pump, args=(run,), daemon=True).start()
        threading.Thread(target=self._watch, args=(run, read_fd), daemon=True).start()
        return run.snapshot()

    def _pump(self, run):
        stream = run.process.stdout
        while True:
            chunk = stream.read1(4096) if hasattr(stream, "read1") else stream.read(4096)
            if not chunk:
                return
            with run.lock:
                room = run.limits.output_bytes - len(run.output)
                if room > 0:
                    run.output += chunk[:room]
                if len(chunk) > room:
                    run.truncated = True

    def _watch(self, run, read_fd):
        report = {}
        reader = threading.Thread(target=lambda: report.update(_read_report(read_fd)), daemon=True)
        reader.start()
        deadline = run.started + run.limits.wall_seconds
        reason = None
        while True:
            try:
                run.process.wait(timeout=0.1)
                break
            except subprocess.TimeoutExpired:
                pass
            with run.lock:
                requested = run.reason
            if requested == "STOPPED":
                reason = "STOPPED"
                self._kill(run)
            elif time.monotonic() > deadline:
                reason = "WALL_TIMEOUT"
                self._kill(run)
        reader.join(timeout=2)
        code = run.process.returncode
        with run.lock:
            if run.reason == "STOPPED":
                # A requested stop latches landing, so the program may fail on its
                # own (e.g. "Command interrupted") before the kill lands.
                reason = "STOPPED"
        if reason is None:
            if code in (-signal.SIGXCPU, -signal.SIGKILL) and report.get("status") is None:
                reason = "CPU_LIMIT" if code == -signal.SIGXCPU else "KILLED"
            elif report.get("status") == "ok":
                reason = "COMPLETED"
            elif (report.get("error") or {}).get("type") == "MemoryError":
                reason = "MEMORY_LIMIT"
            elif report.get("status") == "error":
                reason = "EXCEPTION"
            else:
                reason = "EXITED"
        with run.lock:
            run.applied = report.get("limits_applied")
            run.identity = report.get("identity")
        state = "finished" if reason == "COMPLETED" else ("stopped" if reason == "STOPPED" else "failed")
        self._finish(run, state, reason, code, report.get("error"))

    def _kill(self, run):
        try:
            os.killpg(run.process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass

    def _finish(self, run, state, reason, code, error):
        # The program's lease must never outlive the program: land if needed.
        with self.supervisor.lock:
            session = run.session
            if session and self.supervisor.session == session:
                if reason != "COMPLETED":
                    # Record why the program ended; landing is latched by stop().
                    self.supervisor.stop("PROGRAM_" + reason)
                    self.supervisor.session = None
                else:
                    self.supervisor.release(session)
        with run.lock:
            run.state = state
            run.reason = reason
            run.returncode = code
            run.error = error
            run.finished = time.monotonic()
        if run.workdir:
            _remove_tree(run.workdir)

    def stop(self, run_id=None):
        with self.lock:
            run = self.current
        if not run or (run_id and run.id != run_id):
            raise FlightError("UNKNOWN_PROGRAM", "No such program")
        with run.lock:
            if run.state in ("starting", "running"):
                run.reason = "STOPPED"
        return run.snapshot()

    def status(self, run_id=None):
        with self.lock:
            run = self.current
        if not run or (run_id and run.id != run_id):
            raise FlightError("UNKNOWN_PROGRAM", "No such program")
        return run.snapshot()

    def shutdown(self):
        with self.lock:
            run = self.current
        if run and run.process and run.process.poll() is None:
            self.stop(run.id)
            run.process.wait(timeout=5)


def _read_report(fd):
    data = bytearray()
    with os.fdopen(fd, "rb") as stream:
        while len(data) < 65536:
            chunk = stream.read(4096)
            if not chunk:
                break
            data += chunk
    try:
        value = json.loads(data.decode("utf-8"))
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def _remove_tree(path):
    for root, dirs, files in os.walk(path, topdown=False):
        for name in files:
            try:
                os.unlink(os.path.join(root, name))
            except OSError:
                pass
        for name in dirs:
            try:
                os.rmdir(os.path.join(root, name))
            except OSError:
                pass
    try:
        os.rmdir(path)
    except OSError:
        pass


def main(argv=None):
    """``python -m zymyr.sandbox check FILE...`` — validate programs offline."""
    import argparse
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("command", choices=("check",))
    parser.add_argument("files", nargs="+")
    args = parser.parse_args(argv)
    failed = 0
    for name in args.files:
        try:
            check_source(Path(name).read_text(encoding="utf-8"))
            print(f"{name}: OK")
        except ProgramRejected as exc:
            failed += 1
            print(f"{name}:{exc.line or 0}: {exc}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
