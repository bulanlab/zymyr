"""Teacher class journal: roster, pilot, server-side attempt records, progress."""
import json
import tempfile
import threading
import unittest
from pathlib import Path

from zymyr import Drone, FlightError
from zymyr.classroom import ClassJournal, progress
from zymyr.teacher import TeacherControl
from tests.test_sandbox import ServerHarness


class JournalTests(unittest.TestCase):
    def test_roster_and_pilot_rules(self):
        j = ClassJournal()
        self.assertEqual(j.set_roster(["  Айгерим  Н.", "Даulet", "Айгерим Н."]), ["Айгерим Н.", "Даulet"])
        with self.assertRaises(FlightError):
            j.set_pilot("Кто-то другой")
        self.assertEqual(j.set_pilot("Даulet"), "Даulet")
        with self.assertRaises(FlightError):
            j.set_roster(["x" * 41])
        with self.assertRaises(FlightError):
            j.set_roster(["bad\x07name"])

    def test_one_entry_per_session_and_lesson_and_progress(self):
        j = ClassJournal()
        j.set_pilot("Ali")
        j.bind("s1")
        j.record("s1", "02_square", dict(status="failed", code="x"), "blocks")
        j.record("s1", "02_square", dict(status="failed", code="x"), "blocks")
        j.bind("s2")
        j.record("s2", "02_square", dict(status="passed", code="passed"), "blocks")
        self.assertEqual(len(j.attempts), 2)
        self.assertEqual(progress(j.snapshot()), {"Ali": {"02_square": "passed"}})

    def test_persists_and_survives_damage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "class.json"
            j = ClassJournal(path)
            j.set_roster(["Ali"])
            j.flush()
            self.assertEqual(ClassJournal(path).roster, ["Ali"])
            path.write_text("{broken")
            self.assertEqual(ClassJournal(path).roster, [])
            self.assertTrue(path.with_suffix(".damaged").exists())


class ServerJournalTests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness()
        self.addCleanup(self.h.server.shutdown)
        self.addCleanup(self.h.halt.set)
        self.api = Drone(self.h.url, self.h.token)._request

    def test_attempt_recorded_from_server_assessment_with_pilot(self):
        self.api("class_roster", roster=["Ali", "Aru"])
        self.api("class_pilot", pilot="Aru")
        with Drone(self.h.url, self.h.token) as drone:
            drone.takeoff(0.8)
            self.assertEqual(self.api("class_get")["flying"], "Aru")
            drone.land()
            report = drone._request("lesson_report", lesson="01_first_takeoff")
        snap = self.api("class_get")
        self.assertIsNone(snap["flying"])
        self.assertEqual(len(snap["attempts"]), 1)
        entry = snap["attempts"][0]
        self.assertEqual((entry["pilot"], entry["lesson"], entry["status"]), ("Aru", "01_first_takeoff", report["status"]))
        self.assertIn("Aru", snap["progress"])
        with self.assertRaises(FlightError):
            self.api("class_pilot", pilot="Not on list")

    def test_student_programs_cannot_touch_the_journal(self):
        from zymyr.sandbox import RUN_ACTIONS
        self.assertFalse({"class_get", "class_pilot", "class_roster"} & set(RUN_ACTIONS))


class TeacherLockTests(unittest.TestCase):
    def test_password_check_does_not_hold_the_control_lock(self):
        teacher = TeacherControl("correct horse battery")
        h = ServerHarness(teacher=teacher)
        self.addCleanup(h.server.shutdown)
        self.addCleanup(h.halt.set)
        free = []
        original = teacher.verify

        def verify(password):
            def probe():
                got = h.supervisor.lock.acquire(timeout=0.2)
                if got:
                    h.supervisor.lock.release()
                free.append(got)
            t = threading.Thread(target=probe)
            t.start()
            t.join()
            return original(password)
        teacher.verify = verify
        api = Drone(h.url, h.token)._request
        self.assertEqual(api("class_roster", roster=["Ali"], password="correct horse battery")["roster"], ["Ali"])
        with self.assertRaises(FlightError) as bad:
            teacher.next_attempt = 0
            api("class_roster", roster=["Bob"], password="wrong password!!")
        self.assertEqual(bad.exception.code, "TEACHER_AUTH")
        self.assertEqual(free, [True, True])


if __name__ == "__main__":
    unittest.main()
