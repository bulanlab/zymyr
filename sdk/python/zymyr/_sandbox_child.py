"""Child-process bootstrap for zymyr.sandbox. Not a public API.

Runs inside ``python -I``. Reads one JSON config from stdin, lowers resource
limits, pre-imports the SDK, installs an audit hook and executes the program.
A JSON result is written to the file descriptor named in argv[2].
"""
import builtins
import json
import math
import os
import random
import socket
import sys
import sysconfig
import time
import traceback
import types


def apply_limits(limits):
    applied = {}
    try:
        import resource
    except ImportError:  # Non-POSIX: parent wall clock and output cap remain.
        return applied
    wanted = {
        "RLIMIT_CPU": (limits["cpu_seconds"], limits["cpu_seconds"] + 1),
        "RLIMIT_AS": (limits["memory_bytes"], limits["memory_bytes"]),
        "RLIMIT_NOFILE": (limits["open_files"], limits["open_files"]),
        "RLIMIT_FSIZE": (0, 0),
        "RLIMIT_CORE": (0, 0),
    }
    if limits.get("nproc"):  # only meaningful for a dedicated account
        wanted["RLIMIT_NPROC"] = (limits["nproc"], limits["nproc"])
    for name, value in wanted.items():
        key = getattr(resource, name, None)
        if key is None:
            continue
        try:
            soft, hard = resource.getrlimit(key)
            if hard != resource.RLIM_INFINITY:
                value = (min(value[0], hard), min(value[1], hard))
            resource.setrlimit(key, value)
            applied[name] = list(resource.getrlimit(key))
        except (ValueError, OSError):
            applied[name] = None  # e.g. RLIMIT_AS is not enforceable on macOS
    return applied


BLOCKED_EVENTS = (
    "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty",
    "os.kill", "os.killpg", "os.remove", "os.rmdir", "os.rename", "os.mkdir",
    "os.chmod", "os.chown", "os.link", "os.symlink", "os.truncate", "os.utime",
    "os.setxattr", "os.removexattr", "os.listdir", "os.scandir", "os.chdir",
    "os.putenv", "os.unsetenv", "os.startfile", "subprocess.", "_posixsubprocess",
    "pty.", "ctypes.", "shutil.", "glob.", "sys._getframe", "sys._current_frames",
    "sys.settrace", "sys.setprofile", "sys.addaudithook", "sys.setrecursionlimit",
    "resource.setrlimit", "resource.prlimit", "mmap.", "marshal.", "pickle.",
    "socket.bind", "socket.sendto", "socket.sendmsg", "socket.gethostbyname",
    "socket.gethostbyaddr", "socket.sethostname", "code.__new__", "function.__new__",
    "cpython.run_", "cpython.remote_debugger", "fcntl.", "signal.", "syslog.",
    "webbrowser.", "winreg.", "msvcrt.",
)
LOOPBACK = ("127.0.0.1", "localhost", "::1")


def install_guard(endpoint_host, endpoint_port, allowed_code, read_roots):
    """Install an irremovable audit hook. Only ``allowed_code`` may be exec'd, once."""
    allowed_hosts = set(LOOPBACK) if endpoint_host in LOOPBACK else {endpoint_host}
    state = dict(exec_used=False)
    roots = tuple(os.path.realpath(r) + os.sep for r in read_roots if r)
    stream_types = (socket.SOCK_STREAM, -1)
    inet = (socket.AF_INET, socket.AF_INET6, -1)

    def deny(event):
        raise PermissionError(f"Not permitted in student programs: {event}")

    def hook(event, args):
        if event == "exec":
            if args and args[0] is allowed_code and not state["exec_used"]:
                state["exec_used"] = True
                return
            deny(event)
        if event in ("compile", "import"):
            deny(event)
        if event == "open":
            path, mode, flags = (list(args) + [None, None, None])[:3]
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
            if writing or not isinstance(path, (str, bytes)):
                deny("open")
            real = os.path.realpath(os.fsdecode(path))
            if not real.startswith(roots):
                deny("open")
            return
        if event == "socket.__new__":
            family, kind = args[1], args[2]
            # Strip SOCK_NONBLOCK/SOCK_CLOEXEC flags that Linux may OR into the type.
            base = kind & 0xF if isinstance(kind, int) and kind > 0 else kind
            if family not in inet or base not in stream_types:
                deny("socket (only the mission service over TCP)")
            return
        if event == "socket.connect":
            address = args[1]
            if not (isinstance(address, tuple) and address[0] in allowed_hosts and address[1] == endpoint_port):
                deny("network connection outside the mission service")
            return
        if event == "socket.getaddrinfo":
            host = args[0]
            if isinstance(host, bytes):
                host = host.decode("ascii", "replace")
            if host not in allowed_hosts:
                deny("name lookup")
            return
        for prefix in BLOCKED_EVENTS:
            if event.startswith(prefix):
                deny(event)

    sys.addaudithook(hook)


def restricted_builtins(modules):
    from zymyr.sandbox import REMOVED_BUILTINS

    def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name not in modules:
            raise ImportError(f"Module '{name}' is not available in student programs")
        return modules[name]

    table = {k: v for k, v in vars(builtins).items() if k not in REMOVED_BUILTINS}
    table["__import__"] = safe_import
    return table


def student_line(tb):
    line = None
    for frame in traceback.extract_tb(tb):
        if frame.filename == "<student>":
            line = frame.lineno
    return line


def main():
    report_fd = int(sys.argv[2])
    report = {}
    try:
        config = json.loads(sys.stdin.buffer.read(1024 * 1024))
        sys.stdin.close()
        report["limits_applied"] = apply_limits(config["limits"])
        report["identity"] = dict(uid=os.getuid(), euid=os.geteuid(), gid=os.getgid(), groups=sorted(os.getgroups()))
        os.environ.clear()
        os.environ["ZYMYR_URL"] = config["endpoint"]
        os.environ["ZYMYR_TOKEN"] = config["token"]
        from urllib.parse import urlsplit
        import encodings.idna  # noqa: F401  (pre-load lazily imported codec)
        import http.client, urllib.request, email.parser, email.feedparser, uuid  # noqa: F401,E401
        import zymyr
        from zymyr import sandbox
        from zymyr.client import Drone, Marker, Position, Telemetry
        from zymyr.core import FlightError
        sandbox.check_source(config["source"])
        code = compile(config["source"], "<student>", "exec", dont_inherit=True)
        facade = types.ModuleType("zymyr", "BULAN ZYMYR student SDK")
        for name, value in dict(Drone=Drone, FlightError=FlightError, Position=Position,
                                Marker=Marker, Telemetry=Telemetry, __version__=zymyr.__version__).items():
            setattr(facade, name, value)
        modules = dict(math=math, random=random, time=time, zymyr=facade)
        namespace = {"__name__": "__main__", "__builtins__": restricted_builtins(modules)}
        split = urlsplit(config["endpoint"])
        roots = {sysconfig.get_paths().get(k) for k in ("stdlib", "platstdlib", "purelib", "platlib")}
        roots.add(os.path.dirname(os.path.dirname(os.path.abspath(zymyr.__file__))))
        install_guard(split.hostname, split.port, code, roots)
    except BaseException as exc:  # Setup failure is a runner fault, not a student error.
        report.update(status="setup_error", error=dict(type=type(exc).__name__, message=str(exc)[:500]))
        _write(report_fd, report)
        os._exit(3)
    status = 0
    try:
        exec(code, namespace)
        report["status"] = "ok"
    except SystemExit as exc:
        ok = exc.code in (None, 0)
        report["status"] = "ok" if ok else "error"
        if not ok:
            report["error"] = dict(type="SystemExit", message=str(exc.code)[:500], line=student_line(exc.__traceback__))
            status = 1
    except BaseException as exc:
        status = 1
        code_value = getattr(exc, "code", None)
        report["status"] = "error"
        report["error"] = dict(type=type(exc).__name__, message=str(exc)[:500],
                               code=code_value if isinstance(code_value, str) else None,
                               line=student_line(exc.__traceback__))
        try:
            frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == "<student>"]
            text = "Traceback (student code):\n" + "".join(
                f"  line {f.lineno}, in {f.name}\n" for f in frames) + f"{type(exc).__name__}: {exc}\n"
            sys.stderr.write(text)
        except BaseException:
            pass
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except BaseException:
        pass
    _write(report_fd, report)
    os._exit(status)


def _write(fd, report):
    data = json.dumps(report, default=str).encode()
    while data:
        written = os.write(fd, data)
        data = data[written:]
    os.close(fd)


if __name__ == "__main__":
    main()
