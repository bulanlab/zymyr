"""ROS 2 student API core (Pro level): every request goes through the SDK session,
so supervisor limits still apply; one command at a time; stop is never blocked."""
import sys
import threading
import unittest
from pathlib import Path

from zymyr import Drone
from tests.test_sandbox import ServerHarness

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ros2/zymyr_bridge"))
from zymyr_bridge.student_api import StudentApi, yaw_quaternion  # noqa: E402


class StudentApiTests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness()
        self.addCleanup(self.h.server.shutdown)
        self.addCleanup(self.h.halt.set)

    def test_takeoff_goal_land(self):
        with Drone(self.h.url, self.h.token) as drone:
            api = StudentApi(drone, takeoff_height=0.8, speed=0.3)
            self.assertTrue(api.takeoff()["ok"])
            result = api.goal(0.3, 0.0, 0.8)
            self.assertTrue(result["ok"], result)
            self.assertAlmostEqual(result["position"]["x"], 0.3, delta=0.15)
            self.assertFalse(api.telemetry().landed)
            self.assertTrue(api.land()["ok"])

    def test_limits_and_frames_still_enforced(self):
        with Drone(self.h.url, self.h.token) as drone:
            api = StudentApi(drone)
            api.takeoff()
            self.assertEqual(api.goal(9.0, 0.0, 0.8)["code"], "GEOFENCE")
            self.assertEqual(api.goal(0.0, 0.0, 0.8, frame_id="base_link")["code"], "FRAME")
            api.land()

    def test_one_command_at_a_time_but_stop_always_passes(self):
        with Drone(self.h.url, self.h.token) as drone:
            api = StudentApi(drone, speed=0.2)
            api.takeoff()
            worker = threading.Thread(target=api.goal, args=(1.0, 0.0, 0.8))
            worker.start()
            while not api.busy.locked():
                pass
            self.assertEqual(api.goal(0.0, 0.5, 0.8)["code"], "BUSY")
            self.assertTrue(api.stop()["ok"])
            worker.join(timeout=30)
            self.assertTrue(self.h.wait_landed())

    def test_yaw_quaternion(self):
        x, y, z, w = yaw_quaternion(3.141592653589793 / 2)
        self.assertAlmostEqual(z, 0.7071, places=3)
        self.assertAlmostEqual(w, 0.7071, places=3)


if __name__ == "__main__":
    unittest.main()
