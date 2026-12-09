"""Camera frame buffer for the browser video view.

Video is a viewing aid only. Flight control and lesson assessment never use
these frames; ArUco localisation runs separately in zymyr_bridge.vision_node.
Frames are kept in memory only (latest frame), never written to disk.
"""
from collections import deque
from dataclasses import dataclass
import math
import struct
import threading
import time

MAX_FRAME_BYTES = 2_000_000
STALE_AFTER = 1.0  # seconds; older frames are refused instead of shown


@dataclass(frozen=True)
class Frame:
    data: bytes
    mime: str
    seq: int
    width: int
    height: int
    source: str
    received: float
    capture_age: object  # float seconds at receipt, or None when the sensor clock is unusable


class FrameBuffer:
    """Thread-safe holder of the latest encoded frame and simple rate statistics."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.frame = None
        self.seq = 0
        self.times = deque(maxlen=30)
        self.rejected = 0

    def publish(self, data, mime, width, height, source, capture_age=None):
        if not isinstance(data, (bytes, bytearray)) or not 0 < len(data) <= MAX_FRAME_BYTES:
            with self.lock:
                self.rejected += 1
            return None
        if capture_age is not None and not (isinstance(capture_age, (int, float)) and math.isfinite(capture_age)
                                            and -0.05 <= capture_age <= 10):
            capture_age = None
        with self.lock:
            self.seq += 1
            now = self.clock()
            self.times.append(now)
            self.frame = Frame(bytes(data), mime, self.seq, int(width), int(height), source, now,
                               None if capture_age is None else max(0.0, float(capture_age)))
            return self.frame

    def latest(self):
        """Return (frame, age_seconds) where age includes known sensor-to-receipt delay."""
        with self.lock:
            frame = self.frame
            if frame is None:
                return None
            age = self.clock() - frame.received + (frame.capture_age or 0.0)
            return frame, age

    def stats(self):
        with self.lock:
            frame = self.frame
            times = list(self.times)
            now = self.clock()
            rejected = self.rejected
        fps = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 and times[-1] > times[0] else 0.0
        if frame is None:
            return dict(available=False, fps=0.0, rejected=rejected, stale_after=STALE_AFTER)
        age = now - frame.received + (frame.capture_age or 0.0)
        return dict(available=age <= STALE_AFTER, source=frame.source, seq=frame.seq, mime=frame.mime,
                    width=frame.width, height=frame.height, bytes=len(frame.data), fps=round(fps, 2),
                    age=round(age, 4), capture_age_known=frame.capture_age is not None,
                    rejected=rejected, stale_after=STALE_AFTER)


def bmp_gray(width, height, pixels):
    """Encode 8-bit grayscale rows (top to bottom) as an uncompressed BMP."""
    stride = (width + 3) & ~3
    palette = b"".join(bytes((i, i, i, 0)) for i in range(256))
    body = b"".join(bytes(row) + b"\0" * (stride - width) for row in reversed(pixels))
    offset = 14 + 40 + len(palette)
    header = struct.pack("<2sIHHI", b"BM", offset + len(body), 0, 0, offset)
    info = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 8, 0, len(body), 2835, 2835, 256, 0)
    return header + info + palette + body


class TestCamera:
    """Synthetic downward view for the kinematic TestBackend. NOT a camera.

    Renders the floor checkerboard and the TestBackend marker fixtures as seen
    from the test double's position, labelled source="test_pattern".
    """
    __test__ = False
    FIXTURES = ((0.0, 0.0), (0.6, 0.6), (-0.6, 0.6), (-0.6, -0.6))

    def __init__(self, backend, width=160, height=120, max_fps=10.0, clock=time.monotonic):
        self.backend = backend
        self.width, self.height = width, height
        self.period = 1.0 / max_fps
        self.clock = clock
        self.buffer = FrameBuffer(clock)
        self.last = -math.inf
        self.lock = threading.Lock()

    def render(self):
        t = self.backend.telemetry()
        x0, y0, z = t.xyz
        view = max(z, 0.3) * 1.2  # metres across the image width
        scale = self.width / view
        cx, cy = self.width / 2, self.height / 2
        tile = 0.3
        rows = []
        for py in range(self.height):
            wy = y0 + (cy - py) / scale
            row = bytearray(self.width)
            for px in range(self.width):
                wx = x0 + (px - cx) / scale
                row[px] = 150 if (math.floor(wx / tile) + math.floor(wy / tile)) % 2 else 105
            rows.append(row)
        half = 0.05 * scale
        for fx, fy in self.FIXTURES:
            mx, my = cx + (fx - x0) * scale, cy - (fy - y0) * scale
            for py in range(max(0, int(my - half)), min(self.height, int(my + half) + 1)):
                for px in range(max(0, int(mx - half)), min(self.width, int(mx + half) + 1)):
                    inner = abs(px - mx) < half * 0.6 and abs(py - my) < half * 0.6
                    rows[py][px] = 255 if inner else 0
        return bmp_gray(self.width, self.height, rows)

    def latest(self):
        with self.lock:
            now = self.clock()
            if now - self.last >= self.period:
                self.last = now
                self.buffer.publish(self.render(), "image/bmp", self.width, self.height, "test_pattern", 0.0)
        return self.buffer.latest()

    def stats(self):
        self.latest()
        return self.buffer.stats()
