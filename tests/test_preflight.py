"""Read-only preflight: passes on a healthy service, names what is wrong otherwise."""
import unittest

from zymyr import Drone
from zymyr.preflight import BATTERY_START_MIN, host_checks, run, service_checks
from tests.test_sandbox import ServerHarness

HEALTHY = dict(telemetry_fresh=True, position_valid=True, battery=0.9, landed=True, armed=False,
               latched=False, reason=None, state="IDLE",
               diagnostics=dict(map_observation_fresh=True, external_position_fused=True,
                                external_height_fused=True, attitude_aligned=True,
                                channels=dict(vehicle_status=dict(publishers=1, age=0.05))))


def failed(checks):
    return [k for k, passed, _ in checks if passed is False]


class PreflightTests(unittest.TestCase):
    def test_healthy_px4_status_passes(self):
        self.assertEqual(failed(service_checks(HEALTHY, dict(available=True, age=0.1))), [])

    def test_each_problem_is_named(self):
        bad = dict(HEALTHY, battery=BATTERY_START_MIN - 0.05, landed=False, armed=True, latched=True,
                   reason="BATTERY_LOW", diagnostics=dict(HEALTHY["diagnostics"], map_observation_fresh=False,
                   channels=dict(vehicle_status=dict(publishers=0, age=0.05))))
        self.assertEqual(sorted(failed(service_checks(bad, dict(available=False)))),
                         ["battery", "channels", "landed", "latch", "map", "video"])

    def test_video_not_configured_is_not_a_failure(self):
        self.assertNotIn("video", [k for k, _, _ in service_checks(HEALTHY, dict(available=False, configured=False))])

    def test_against_running_service_is_read_only(self):
        h = ServerHarness()
        self.addCleanup(h.server.shutdown)
        self.addCleanup(h.halt.set)
        ok, checks = run(h.url, h.token, host=False)
        self.assertTrue(ok, checks)
        self.assertIsNone(h.supervisor.session)
        self.assertEqual(h.supervisor.state, "IDLE")

    def test_unreachable_service_fails(self):
        ok, checks = run("http://127.0.0.1:9", "x", host=False)
        self.assertFalse(ok)
        self.assertEqual(checks[0][0], "service")

    def test_host_checks_handle_missing_sensors(self):
        checks = dict((k, p) for k, p, _ in host_checks(thermal="/nonexistent", loadavg="/nonexistent"))
        self.assertIsNone(checks["temp"])
        self.assertIn("disk", checks)


if __name__ == "__main__":
    unittest.main()
