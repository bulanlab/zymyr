"""Browser video path: frame buffer, synthetic test camera, HTTP endpoint and
the ROS image encoder. The test camera is a labelled test pattern, and the ROS
encoder is exercised with fake messages: neither proves Gazebo or a real camera."""
import json
from pathlib import Path
import struct
import sys
import types
import unittest
import urllib.error
import urllib.request
import pytest
from zymyr.testing import TestBackend
import math
import os
import shutil
import tempfile
from zymyr.video import (STALE_AFTER, FileFrameSource, FrameBuffer, TestCamera, bmp_gray,
                         read_frame_file, write_frame_file)
from tests.test_sandbox import ServerHarness

ROOT = Path(__file__).resolve().parents[1]


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class FrameBufferTests(unittest.TestCase):
    def test_age_includes_capture_delay_and_fps(self):
        clock = Clock()
        buffer = FrameBuffer(clock)
        self.assertIsNone(buffer.latest())
        self.assertFalse(buffer.stats()["available"])
        for _ in range(5):
            buffer.publish(b"x", "image/jpeg", 4, 3, "unit", capture_age=0.05)
            clock.now += 0.1
        frame, age = buffer.latest()
        self.assertEqual(frame.seq, 5)
        self.assertAlmostEqual(age, 0.15)
        stats = buffer.stats()
        self.assertAlmostEqual(stats["fps"], 10.0, places=1)
        self.assertTrue(stats["capture_age_known"])
        clock.now += STALE_AFTER
        self.assertFalse(buffer.stats()["available"])

    def test_rejects_bad_frames_and_unknown_clock(self):
        buffer = FrameBuffer(Clock())
        self.assertIsNone(buffer.publish(b"", "image/jpeg", 1, 1, "unit"))
        self.assertIsNone(buffer.publish(b"x" * 3_000_000, "image/jpeg", 1, 1, "unit"))
        self.assertEqual(buffer.stats()["rejected"], 2)
        for bad in (float("nan"), -5.0, 3600.0, "0.1"):
            frame = buffer.publish(b"x", "image/jpeg", 1, 1, "unit", capture_age=bad)
            self.assertIsNone(frame.capture_age, bad)


class FrameFileTests(unittest.TestCase):
    """Cross-process hand-over from the camera process to zymyr-server."""

    def setUp(self):
        self.directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.directory, True)
        self.clock = Clock()

    def test_round_trip_age_and_fps(self):
        source = FileFrameSource(self.directory, self.clock)
        self.assertIsNone(source.latest())
        for seq in range(1, 4):
            write_frame_file(self.directory, b"\xff\xd8jpeg%d" % seq, "image/jpeg", 64, 48, "unit", seq, 0.04, self.clock)
            self.assertEqual(source.latest()[0].seq, seq)
            self.clock.now += 0.1
        frame, age = source.latest()
        self.assertEqual((frame.data, frame.width, frame.height, frame.source), (b"\xff\xd8jpeg3", 64, 48, "unit"))
        self.assertAlmostEqual(age, 0.14)
        stats = source.stats()
        self.assertAlmostEqual(stats["fps"], 10.0, places=1)
        self.assertTrue(stats["available"])
        self.clock.now += STALE_AFTER
        self.assertFalse(source.stats()["available"])
        self.assertEqual(os.listdir(self.directory), ["latest.frame"])  # no temporary left

    def test_malformed_files_and_future_clock(self):
        source = FileFrameSource(self.directory, self.clock)
        path = os.path.join(self.directory, "latest.frame")
        for blob in (b"", b"garbage", b"ZYMYRFR1\xff\xff\xff\xff", b"ZYMYRFR1\x02\x00\x00\x00[]x"):
            with open(path, "wb") as stream:
                stream.write(blob)
            os.utime(path, ns=(len(blob), len(blob)))
            self.assertIsNone(source.latest(), blob)
        self.assertGreaterEqual(source.stats()["rejected"], 3)
        write_frame_file(self.directory, b"x", "text/html", 1, 1, "unit", 1, None, self.clock)
        self.assertIsNone(source.latest())  # only image types are served
        write_frame_file(self.directory, b"x", "image/jpeg", 1, 1, "unit", 2, None, lambda: self.clock.now + 50)
        frame, age = source.latest()
        self.assertTrue(math.isinf(age))  # writer clock ahead: never treated as fresh
        self.assertIsNone(source.stats()["age"])
        self.assertIsNone(read_frame_file(os.path.join(self.directory, "missing")))

    def test_rejects_oversized_frames(self):
        with self.assertRaises(ValueError):
            write_frame_file(self.directory, b"", "image/jpeg", 1, 1, "unit", 1)


class SyntheticCameraTests(unittest.TestCase):
    def test_bmp_header(self):
        data = bmp_gray(3, 2, [bytearray([0, 128, 255]), bytearray([1, 2, 3])])
        self.assertEqual(data[:2], b"BM")
        size, offset = struct.unpack("<I4xI", data[2:14])
        self.assertEqual((size, offset), (len(data), 14 + 40 + 1024))
        width, height = struct.unpack("<ii", data[18:26])
        self.assertEqual((width, height), (3, 2))
        # Bottom-up rows padded to 4 bytes.
        self.assertEqual(data[offset:offset + 8], bytes([1, 2, 3, 0, 0, 128, 255, 0]))

    def test_pattern_follows_test_double_and_decodes(self):
        clock = Clock()
        backend = TestBackend(clock)
        camera = TestCamera(backend, clock=clock)
        first, _ = camera.latest()
        self.assertEqual((first.source, first.mime, first.capture_age), ("test_pattern", "image/bmp", 0.0))
        self.assertIs(camera.latest()[0], first)  # rate limited
        backend.t.xyz = (0.6, 0.6, 0.8)
        clock.now += 0.2
        second, _ = camera.latest()
        self.assertEqual(second.seq, 2)
        self.assertNotEqual(first.data, second.data)
        cv2 = pytest.importorskip("cv2")
        import numpy as np
        image = cv2.imdecode(np.frombuffer(second.data, np.uint8), cv2.IMREAD_GRAYSCALE)
        self.assertEqual(image.shape, (120, 160))
        # The fixture under the aircraft is drawn at the image centre.
        self.assertEqual(int(image[60, 80]), 255)


class VideoHttpTests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness(video=_LazyCamera())
        self.h.server.video.bind(self.h.backend)

    def tearDown(self):
        self.h.close()

    def get(self, token):
        request = urllib.request.Request(self.h.url + "/video/frame", headers={"Authorization": "Bearer " + token})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as error:
            return error.code, dict(error.headers), error.read()

    def test_file_source_served_over_http(self):
        directory = tempfile.mkdtemp()
        self.h.server.video.camera = FileFrameSource(directory)
        status, _, body = self.get(self.h.token)
        self.assertEqual((status, json.loads(body)["code"]), (503, "VIDEO_UNAVAILABLE"))
        write_frame_file(directory, b"\xff\xd8\xff", "image/jpeg", 2, 2, "ros:/zymyr/down/image", 7, 0.02)
        status, headers, body = self.get(self.h.token)
        self.assertEqual((status, body, headers["X-Zymyr-Frame-Seq"]), (200, b"\xff\xd8\xff", "7"))
        self.assertEqual(headers["X-Zymyr-Capture-Age-Known"], "1")
        self.assertGreaterEqual(float(headers["X-Zymyr-Frame-Age-Ms"]), 20)
        os.unlink(os.path.join(directory, "latest.frame"))
        os.rmdir(directory)

    def test_frame_requires_master_credential(self):
        status, _, body = self.get("wrong")
        self.assertEqual((status, json.loads(body)["code"]), (401, "AUTH"))

    def test_frame_and_latency_headers(self):
        status, headers, body = self.get(self.h.token)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "image/bmp")
        self.assertEqual(headers["X-Zymyr-Frame-Source"], "test_pattern")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertGreaterEqual(float(headers["X-Zymyr-Frame-Age-Ms"]), 0)
        self.assertEqual(body[:2], b"BM")
        _, stats = self.h.api("video_status")
        self.assertTrue(stats["available"])
        self.assertEqual(stats["source"], "test_pattern")

    def test_stale_and_missing_frames_are_refused(self):
        clock = Clock()
        camera = TestCamera(self.h.backend, clock=clock)
        self.h.server.video.camera = camera
        self.assertEqual(self.get(self.h.token)[0], 200)
        # The camera stops producing (render rate limit) while time passes.
        camera.period = float("inf")
        clock.now += STALE_AFTER + 0.5
        status, _, body = self.get(self.h.token)
        self.assertEqual((status, json.loads(body)["code"]), (503, "VIDEO_STALE"))
        self.h.close()
        self.h = ServerHarness()
        status, _, body = self.get(self.h.token)
        self.assertEqual((status, json.loads(body)["code"]), (503, "VIDEO_UNAVAILABLE"))
        _, stats = self.h.api("video_status")
        self.assertEqual(stats, dict(available=False, configured=False))

    def test_editor_csp_allows_blob_images_only_from_self(self):
        with urllib.request.urlopen(self.h.url + "/editor") as response:
            policy = response.headers["Content-Security-Policy"]
        self.assertIn("img-src 'self' blob:", policy)
        self.assertIn("default-src 'self'", policy)


class _LazyCamera:
    """Lets the harness create the TestBackend before the camera binds to it."""
    def bind(self, backend):
        self.camera = TestCamera(backend)

    def latest(self):
        return self.camera.latest()

    def stats(self):
        return self.camera.stats()


class RosEncoderTests(unittest.TestCase):
    def setUp(self):
        self.cv2 = pytest.importorskip("cv2")
        import numpy as np
        self.np = np
        sys.path.insert(0, str(ROOT / "ros2/zymyr_bridge"))
        self.addCleanup(sys.path.remove, str(ROOT / "ros2/zymyr_bridge"))
        from zymyr_bridge.camera_feed import FrameWriter, encode_image
        self.encode = encode_image
        self.writer_class = FrameWriter

    def message(self, encoding, width, height, channels, step=None, value=None):
        step = step or width * channels
        data = self.np.zeros((height, step), self.np.uint8) if value is None else value
        return types.SimpleNamespace(encoding=encoding, width=width, height=height, step=step, data=data.tobytes())

    def test_rgb_is_converted_and_downscaled(self):
        np = self.np
        image = np.zeros((480, 1280, 3), np.uint8)
        image[:, :, 0] = 255  # pure red in RGB order
        msg = self.message("rgb8", 1280, 480, 3, value=image.reshape(480, -1))
        jpeg, width, height = self.encode(msg)
        self.assertEqual((width, height), (640, 240))
        decoded = self.cv2.imdecode(np.frombuffer(jpeg, np.uint8), self.cv2.IMREAD_COLOR)
        b, g, r = decoded[120, 320]
        self.assertGreater(int(r), 200)
        self.assertLess(int(b), 60)

    def test_mono_and_padded_rows(self):
        msg = self.message("mono8", 10, 4, 1, step=16)
        jpeg, width, height = self.encode(msg)
        self.assertEqual((width, height), (10, 4))
        self.assertEqual(jpeg[:2], b"\xff\xd8")

    def test_rejects_unsupported_or_truncated(self):
        self.assertIsNone(self.encode(self.message("16UC1", 4, 4, 2)))
        bad = self.message("bgr8", 4, 4, 3)
        bad.data = bad.data[:10]
        self.assertIsNone(self.encode(bad))

    def test_writer_is_rate_limited_and_readable_by_server(self):
        directory = tempfile.mkdtemp()
        clock = Clock()
        writer = self.writer_class(directory, max_fps=10, clock=clock)
        msg = self.message("mono8", 8, 8, 1)
        self.assertTrue(writer.offer(msg, lambda m: 0.03))
        self.assertFalse(writer.offer(msg, lambda m: 0.03))  # within 100 ms
        clock.now += 0.11
        self.assertTrue(writer.offer(msg, lambda m: None))
        frame, age = FileFrameSource(directory, clock).latest()
        self.assertEqual((frame.seq, frame.mime, frame.capture_age), (2, "image/jpeg", None))
        self.assertFalse(writer.offer(self.message("16UC1", 4, 4, 2), lambda m: 0))
        os.unlink(os.path.join(directory, "latest.frame"))
        os.rmdir(directory)


class ProcessSeparationTests(unittest.TestCase):
    def test_flight_process_never_decodes_camera_images(self):
        """Image deserialisation must stay out of the supervisor/PX4 process."""
        server = (ROOT / "sdk/python/zymyr/server.py").read_text()
        self.assertNotIn("camera_feed", server)
        self.assertNotIn("rclpy", server)
        self.assertIn("FileFrameSource", server)
