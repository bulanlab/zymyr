"""High-school SDK helpers: telemetry, relative moves, hover waits and marker search.

They are client-side conveniences over existing service actions, so every move is still
checked by the supervisor (geofence, speed, deadlines)."""
import unittest

from zymyr import Drone, FlightError, Telemetry
from tests.test_sandbox import ServerHarness


class Level2Tests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness()
        self.addCleanup(self.h.server.shutdown)
        self.addCleanup(self.h.halt.set)

    def drone(self):
        return Drone(self.h.url, self.h.token)

    def test_telemetry_on_ground_and_in_air(self):
        with self.drone() as drone:
            t = drone.get_telemetry()
            self.assertIsInstance(t, Telemetry)
            self.assertTrue(t.landed and t.fresh and t.valid)
            drone.takeoff(0.8)
            t = drone.get_telemetry()
            self.assertFalse(t.landed)
            self.assertAlmostEqual(t.z, 0.8, delta=0.15)
            self.assertGreater(t.battery, 0)
            drone.land()

    def test_relative_move_and_wait(self):
        with self.drone() as drone:
            drone.takeoff(0.8)
            p = drone.navigate_relative(dx=0.3, speed=0.3)
            self.assertAlmostEqual(p.x, 0.3, delta=0.15)
            drone.wait(0.3)
            with self.assertRaises(FlightError) as bad:
                drone.wait(31)
            self.assertEqual(bad.exception.code, "WAIT")
            drone.land()

    def test_relative_move_outside_cage_is_refused(self):
        with self.drone() as drone:
            drone.takeoff(0.8)
            with self.assertRaises(FlightError) as fence:
                drone.navigate_relative(dx=5)
            self.assertEqual(fence.exception.code, "GEOFENCE")
            drone.land()

    def test_wait_for_marker_found_and_timeout(self):
        with self.drone() as drone:
            drone.takeoff(0.8)
            seen = drone.wait_for_marker(0, timeout=1)
            self.assertEqual(seen.id, 0)
            self.assertIsNone(drone.wait_for_marker(3, timeout=0.3))
            drone.land()

    def test_student_program_can_use_level2_api(self):
        result = self.h.run("from zymyr import Drone\n"
                       "with Drone() as drone:\n"
                       "    drone.takeoff(z=0.8)\n"
                       "    t = drone.get_telemetry()\n"
                       "    print('flying', not t.landed)\n"
                       "    drone.navigate_relative(dx=0.2, speed=0.3)\n"
                       "    drone.wait(0.2)\n"
                       "    drone.land()\n")
        self.assertEqual(result["state"], "finished", result)
        self.assertIn("flying True", result["output"])


class ProFrameTests(unittest.TestCase):
    def test_get_frame_decodes_and_reports_missing_video(self):
        from tests.test_video import _LazyCamera
        h = ServerHarness(video=_LazyCamera())
        h.server.video.bind(h.backend)
        self.addCleanup(h.server.shutdown)
        self.addCleanup(h.halt.set)
        drone = Drone(h.url, h.token)
        deadline = __import__("time").monotonic() + 5
        while True:
            try:
                frame = drone.get_frame()
                break
            except FlightError as exc:
                if __import__("time").monotonic() > deadline:
                    raise
                __import__("time").sleep(0.1)
        self.assertEqual(frame.source, "test_pattern")
        self.assertGreater(len(frame.data), 0)
        try:
            image = frame.to_array()
        except ImportError:
            self.skipTest("vision extra not installed")
        self.assertEqual(image.ndim, 3)

    def test_get_frame_without_video(self):
        h = ServerHarness()
        self.addCleanup(h.server.shutdown)
        self.addCleanup(h.halt.set)
        with self.assertRaises(FlightError) as missing:
            Drone(h.url, h.token).get_frame()
        self.assertEqual(missing.exception.code, "VIDEO_UNAVAILABLE")
        with self.assertRaises(FlightError) as auth:
            Drone(h.url, "wrong-credential").get_frame()
        self.assertEqual(auth.exception.code, "AUTH")


if __name__ == "__main__":
    unittest.main()
