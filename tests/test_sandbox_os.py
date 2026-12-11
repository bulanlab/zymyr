"""OS-level isolation of student programs: dedicated account and kernel firewall.

Account tests need root (or CAP_SETUID/CAP_SETGID) and an unprivileged
"nobody" account; they are skipped otherwise. Firewall tests also change the
host nftables ruleset, so they run only with ZYMYR_SANDBOX_OS_TESTS=1.
Flights use the kinematic TestBackend only.
"""
import json
import os
from pathlib import Path
import pwd
import shutil
import socket
import subprocess
import sys
import time
import unittest
import pytest
from zymyr.core import Supervisor
from zymyr.sandbox import ProgramRunner
from zymyr.testing import TestBackend
from tests.test_sandbox import ServerHarness

ROOT = Path(__file__).resolve().parents[1]
LINUX = sys.platform.startswith("linux")
IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0
try:
    NOBODY = pwd.getpwnam("nobody")
except KeyError:
    NOBODY = None
needs_root = pytest.mark.skipif(not (LINUX and IS_ROOT and NOBODY), reason="needs Linux root and a 'nobody' account")
FLIGHT = ("from zymyr import Drone\nwith Drone() as drone:\n    drone.takeoff(0.8)\n"
          "    print('z ok', drone.get_position().z > 0.3)\n    drone.land()\n")


class AccountValidationTests(unittest.TestCase):
    def test_rejects_root_and_unknown_accounts(self):
        supervisor = Supervisor(TestBackend())
        with self.assertRaises(ValueError):
            ProgramRunner(supervisor, user="root")
        with self.assertRaises(ValueError):
            ProgramRunner(supervisor, user="no-such-zymyr-account")

    @pytest.mark.skipif(IS_ROOT or NOBODY is None or not LINUX, reason="needs a non-root Linux user")
    def test_unprivileged_service_fails_closed(self):
        with self.assertRaises(ValueError) as error:
            ProgramRunner(Supervisor(TestBackend()), user="nobody")
        self.assertIn("CAP_SETUID", str(error.exception))


@needs_root
class DedicatedAccountTests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness(user="nobody")

    def tearDown(self):
        self.h.close()

    def test_program_runs_as_unprivileged_account(self):
        result = self.h.run(FLIGHT, lesson="01_first_takeoff")
        self.assertEqual(result["reason"], "COMPLETED", result)
        self.assertIn("z ok True", result["output"])
        identity = result["identity"]
        self.assertEqual((identity["uid"], identity["euid"], identity["gid"]), (NOBODY.pw_uid, NOBODY.pw_uid, NOBODY.pw_gid))
        self.assertNotIn(0, identity["groups"])
        self.assertEqual(result["limits_applied"]["RLIMIT_NPROC"], [ProgramRunner.DEDICATED_NPROC] * 2)
        self.assertTrue(self.h.wait_landed())


@needs_root
class ServerStartupPolicyTests(unittest.TestCase):
    def launch(self, *extra):
        env = dict(os.environ, ZYMYR_TOKEN="x" * 32)
        env.pop("ZYMYR_SANDBOX_USER", None)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        process = subprocess.Popen([sys.executable, "-m", "zymyr.server", "--backend", "test", "--port", str(port),
                                    "--log", "/tmp/zymyr-startup-events.json", *extra],
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)
        lines = []
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not any(l.startswith("STUDENT PYTHON") for l in lines):
            line = process.stdout.readline()
            if not line:
                break
            lines.append(line.strip())
        process.terminate()
        process.wait(timeout=10)
        return "\n".join(lines)

    def test_root_without_sandbox_user_disables_programs(self):
        self.assertIn("STUDENT PYTHON DISABLED", self.launch())

    def test_root_with_sandbox_user(self):
        self.assertIn("STUDENT PYTHON: separate account nobody", self.launch("--sandbox-user", "nobody"))


FIREWALL_PROBE = r'''
import json, socket, sys
port = int(sys.argv[1]); results = {}
def attempt(name, fn):
    try:
        fn(); results[name] = "allowed"
    except OSError as exc:
        results[name] = "blocked:%d" % exc.errno
def udp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.sendto(b"x", ("127.0.0.1", 7400)); s.close()
def multicast():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.sendto(b"x", ("239.255.0.1", 7400)); s.close()
attempt("service", lambda: socket.create_connection(("127.0.0.1", port), timeout=2).close())
attempt("other_tcp", lambda: socket.create_connection(("127.0.0.1", port + 1), timeout=2).close())
attempt("udp_dds", udp)
attempt("multicast_dds", multicast)
print(json.dumps(results))
'''


@needs_root
@pytest.mark.skipif(os.environ.get("ZYMYR_SANDBOX_OS_TESTS") != "1" or not shutil.which("nft"),
                    reason="changes the host firewall; set ZYMYR_SANDBOX_OS_TESTS=1")
class FirewallTests(unittest.TestCase):
    def test_nft_rules_confine_the_account_to_the_service(self):
        with socket.socket() as listener, socket.socket() as other:
            listener.bind(("127.0.0.1", 0))
            listener.listen(4)
            port = listener.getsockname()[1]
            other.bind(("127.0.0.1", port + 1))
            other.listen(4)
            rules = (ROOT / "image/sandbox/zymyr-sandbox.nft").read_text()
            rules = rules.replace('define SANDBOX_USER = "zymyr-student"', 'define SANDBOX_USER = "nobody"')
            rules = rules.replace("define SERVICE_PORT = 8080", "define SERVICE_PORT = %d" % port)
            subprocess.run(["nft", "-f", "-"], input=rules.encode(), check=True)
            try:
                out = subprocess.run([sys.executable, "-I", "-c", FIREWALL_PROBE, str(port)], user=NOBODY.pw_uid,
                                     group=NOBODY.pw_gid, extra_groups=[], cwd="/", capture_output=True,
                                     text=True, timeout=30)
                as_service = subprocess.run([sys.executable, "-I", "-c", FIREWALL_PROBE, str(port)],
                                            capture_output=True, text=True, timeout=30)
            finally:
                subprocess.run(["nft", "delete", "table", "inet", "zymyr_sandbox"], check=False)
        confined = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertEqual(confined["service"], "allowed")
        for name in ("other_tcp", "udp_dds", "multicast_dds"):
            self.assertTrue(confined[name].startswith("blocked"), (name, confined))
        # The rules only affect the sandbox account.
        unaffected = json.loads(as_service.stdout.strip().splitlines()[-1])
        self.assertEqual((unaffected["service"], unaffected["other_tcp"]), ("allowed", "allowed"))

    def test_sandboxed_flight_under_firewall(self):
        harness = ServerHarness(user="nobody")
        port = harness.server.server_port
        rules = (ROOT / "image/sandbox/zymyr-sandbox.nft").read_text()
        rules = rules.replace('define SANDBOX_USER = "zymyr-student"', 'define SANDBOX_USER = "nobody"')
        rules = rules.replace("define SERVICE_PORT = 8080", "define SERVICE_PORT = %d" % port)
        subprocess.run(["nft", "-f", "-"], input=rules.encode(), check=True)
        try:
            result = harness.run(FLIGHT, lesson="01_first_takeoff")
        finally:
            subprocess.run(["nft", "delete", "table", "inet", "zymyr_sandbox"], check=False)
            harness.close()
        self.assertEqual(result["reason"], "COMPLETED", result)
        self.assertEqual(result["assessment"]["status"], "passed")
        self.assertEqual(result["identity"]["uid"], NOBODY.pw_uid)
