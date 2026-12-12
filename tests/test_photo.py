"""drone.photo(): bounded storage, freshness, HTTP access, recording and student programs."""
import json
import os
import tempfile
import time
import unittest
import urllib.error
import urllib.request

from zymyr.core import FlightError
from zymyr.mission import compile_mission
from zymyr.video import STALE_AFTER, FrameBuffer, PhotoStore, TestCamera
from tests.test_sandbox import ServerHarness
from tests.test_video import Clock, _LazyCamera


class PhotoStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.clock = Clock()
        self.buffer = FrameBuffer(clock=self.clock)

    def test_saves_fresh_frame_with_position(self):
        store = PhotoStore(self.directory)
        self.buffer.publish(b"\xff\xd8\xffjpeg", "image/jpeg", 4, 3, "ros:/zymyr/down/image", capture_age=.05)
        record = store.take(self.buffer, position=dict(x=.6, y=.6, z=.8, yaw=0))
        self.assertEqual(record["name"], "photo-0001.jpg")
        self.assertEqual((record["width"], record["height"], record["mime"]), (4, 3, "image/jpeg"))
        self.assertEqual(record["position"]["x"], .6)
        self.assertGreaterEqual(record["age"], .05)
        meta, data = store.read("photo-0001.jpg")
        self.assertEqual(data, b"\xff\xd8\xffjpeg")
        self.assertEqual(meta["frame_seq"], 1)
        self.assertEqual(sorted(os.listdir(self.directory)), ["photo-0001.jpg"])

    def test_refuses_missing_stale_and_unknown_frames(self):
        store = PhotoStore(self.directory)
        with self.assertRaises(FlightError) as missing:
            store.take(self.buffer)
        self.assertEqual(missing.exception.code, "NO_CAMERA_FRAME")
        with self.assertRaises(FlightError) as none:
            store.take(None)
        self.assertEqual(none.exception.code, "NO_CAMERA_FRAME")
        self.buffer.publish(b"BMxx", "image/bmp", 2, 2, "test")
        self.clock.now += STALE_AFTER + .1
        with self.assertRaises(FlightError) as stale:
            store.take(self.buffer)
        self.assertEqual(stale.exception.code, "PHOTO_STALE")
        self.assertEqual(os.listdir(self.directory), [])

    def test_limits_count_and_bytes_and_names(self):
        store = PhotoStore(self.directory, max_count=2, max_bytes=10)
        self.buffer.publish(b"BM12", "image/bmp", 2, 2, "test")
        store.take(self.buffer)
        store.take(self.buffer)
        with self.assertRaises(FlightError) as full:
            store.take(self.buffer)
        self.assertEqual(full.exception.code, "PHOTO_CAPACITY")
        small = PhotoStore(tempfile.mkdtemp(), max_bytes=5)
        self.buffer.publish(b"BM123456", "image/bmp", 2, 2, "test")
        with self.assertRaises(FlightError):
            small.take(self.buffer)
        for bad in ("../photo-0001.bmp", "photo-1.bmp", "photo-0001.bmp/../x", "latest.frame", None, "photo-0009.bmp"):
            self.assertIsNone(store.read(bad), bad)


class PhotoHttpTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.h = ServerHarness(video=_LazyCamera(), photos=PhotoStore(self.directory))
        self.h.server.video.bind(self.h.backend)

    def tearDown(self):
        self.h.close()

    def get(self, path, token):
        request = urllib.request.Request(self.h.url + path, headers={"Authorization": "Bearer " + token})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, response.headers.get("Content-Type"), response.read()
        except urllib.error.HTTPError as error:
            return error.code, None, error.read()

    def test_photo_requires_session_and_is_recorded(self):
        status, body = self.h.api("photo")
        self.assertEqual(status, 409)  # no control session
        _, acquired = self.h.api("acquire")
        session = acquired["session"]
        status, photo = self.h.api("photo", session=session)
        self.assertEqual(status, 200, photo)
        self.assertEqual(photo["mime"], "image/bmp")
        self.assertIsNotNone(photo["position"])
        status, mime, data = self.get("/photo/" + photo["name"], self.h.token)
        self.assertEqual((status, mime, data[:2]), (200, "image/bmp", b"BM"))
        self.assertEqual(self.get("/photo/" + photo["name"], "wrong")[0], 401)
        self.assertEqual(self.get("/photo/../../etc/passwd", self.h.token)[0], 404)
        _, report = self.h.api("attempt_report", session=session, lesson="01_first_takeoff")
        self.assertEqual([p["name"] for p in report["evidence"]["photos"]], [photo["name"]])
        self.h.api("release", session=session)

    def test_without_photo_store(self):
        self.h.close()
        self.h = ServerHarness(video=_LazyCamera())
        self.h.server.video.bind(self.h.backend)
        _, acquired = self.h.api("acquire")
        status, body = self.h.api("photo", session=acquired["session"])
        self.assertEqual((status, body["code"]), (409, "NO_CAMERA_FRAME"))

    def test_student_program_can_take_photo(self):
        source = ("from zymyr import Drone\n"
                  "with Drone() as drone:\n"
                  "    p = drone.photo()\n"
                  "    print(p.name, p.width, p.height, p.position is not None)\n")
        result = self.h.run(source)
        self.assertEqual(result["state"], "finished", result)
        self.assertIn("photo-0001.bmp 160 120 True", result["output"])


class PhotoMissionTests(unittest.TestCase):
    def test_blockly_photo_step(self):
        mission = compile_mission([dict(action="takeoff", z=.8), dict(action="photo"), dict(action="land")])
        self.assertIn("    drone.photo()", mission["python"])
        with self.assertRaises(FlightError):
            compile_mission([dict(action="takeoff", z=.8), dict(action="photo", extra=1), dict(action="land")])


if __name__ == "__main__":
    unittest.main()
