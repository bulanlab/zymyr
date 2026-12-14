"""Python-level lessons 04 and 05: reference solutions pass the server's own rubric;
an incomplete attempt does not."""
import unittest

from zymyr import Drone
from tests.test_sandbox import ServerHarness
from examples import marker_tour, patrol


class PythonLessonTests(unittest.TestCase):
    def attempt(self, lesson, run):
        h = ServerHarness()
        self.addCleanup(h.server.shutdown)
        self.addCleanup(h.halt.set)
        with Drone(h.url, h.token) as drone:
            run(drone)
            return drone._request("lesson_report", lesson=lesson)

    def test_patrol_two_laps_pass(self):
        self.assertEqual(self.attempt("04_patrol", patrol.run)["status"], "passed")

    def test_patrol_one_lap_is_not_enough(self):
        report = self.attempt("04_patrol", lambda d: patrol.run(d, laps=1))
        self.assertEqual((report["status"], report["code"], report["reached"]), ("incomplete", "patrol", 4))

    def test_marker_tour_passes(self):
        self.assertEqual(self.attempt("05_marker_tour", marker_tour.run)["status"], "passed")

    def test_marker_tour_without_confirming_markers_fails(self):
        def fly_blind(drone):
            drone.takeoff(0.8)
            for x, y in ((0.6, 0.6), (-0.6, 0.6), (0.0, 0.0)):
                drone.navigate(x, y, 0.8, speed=0.5)
            drone.land()
        report = self.attempt("05_marker_tour", fly_blind)
        self.assertEqual((report["status"], report["code"]), ("incomplete", "tour"))


if __name__ == "__main__":
    unittest.main()


class StarterSyncTests(unittest.TestCase):
    def test_editor_starters_match_lesson_files(self):
        import json
        import re
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        code = (root / "sdk/python/zymyr/static/code.js").read_text()
        starters = json.loads(re.search(r"const STARTERS=(\{.*?\});\n", code).group(1))
        for lesson, text in starters.items():
            self.assertEqual(text, (root / "lessons" / lesson / "starter.py").read_text(), lesson)
