"""Camera frame buffer for the browser video view.

Video is a viewing aid only. Flight control and lesson assessment never use
these frames; ArUco localisation runs separately in zymyr_bridge.vision_node.
With PX4, frames come from a separate camera process (zymyr_bridge.camera_feed)
through one atomically replaced file in a RAM directory such as /dev/shm, so
image decoding never runs inside the flight-control process. Only the latest
frame exists; nothing is recorded except frames a program explicitly saves
with drone.photo() (PhotoStore, bounded).
"""
from collections import deque
from dataclasses import dataclass
import math
import struct
import threading
import time
import os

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


FRAME_FILE = "latest.frame"
_MAGIC = b"ZYMYRFR1"


def write_frame_file(directory, data, mime, width, height, source, seq, capture_age=None, clock=time.monotonic):
    """Atomically replace <directory>/latest.frame (header JSON + image bytes).

    Used by the separate camera process so that image handling never runs in
    the flight-control process. time.monotonic is system-wide on Linux, so the
    reader can compute the age of the frame across processes.
    """
    import json
    import os
    if not 0 < len(data) <= MAX_FRAME_BYTES:
        raise ValueError("frame size")
    header = json.dumps(dict(mime=mime, width=int(width), height=int(height), source=source, seq=int(seq),
                             written=clock(), capture_age=capture_age), allow_nan=False).encode()
    path = os.path.join(directory, FRAME_FILE)
    temporary = path + ".tmp"
    with open(temporary, "wb") as stream:
        stream.write(_MAGIC + struct.pack("<I", len(header)) + header + bytes(data))
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)


def read_frame_file(path):
    """Return (header dict, image bytes) or None for a missing or malformed file."""
    import json
    try:
        with open(path, "rb") as stream:
            blob = stream.read(MAX_FRAME_BYTES + 4096)
    except OSError:
        return None
    if len(blob) < 12 or blob[:8] != _MAGIC:
        return None
    size = struct.unpack("<I", blob[8:12])[0]
    if size > 4096 or len(blob) <= 12 + size:
        return None
    try:
        header = json.loads(blob[12:12 + size])
    except ValueError:
        return None
    if not isinstance(header, dict):
        return None
    return header, blob[12 + size:]


class FileFrameSource:
    """Server-side reader of frames written by a separate camera process."""

    def __init__(self, directory, clock=time.monotonic):
        import os
        self.path = os.path.join(directory, FRAME_FILE)
        self.clock = clock
        self.lock = threading.Lock()
        self.signature = None
        self.frame = None
        self.written = None
        self.times = deque(maxlen=30)
        self.rejected = 0

    def _refresh(self):
        import os
        try:
            info = os.stat(self.path)
        except OSError:
            return
        signature = (info.st_mtime_ns, info.st_size, info.st_ino)
        if signature == self.signature:
            return
        self.signature = signature
        parsed = read_frame_file(self.path)
        if parsed is None:
            self.rejected += 1
            return
        header, data = parsed
        try:
            written = float(header["written"])
            capture_age = header.get("capture_age")
            if capture_age is not None and not (isinstance(capture_age, (int, float)) and math.isfinite(capture_age)
                                                and -0.05 <= capture_age <= 10):
                capture_age = None
            frame = Frame(data, str(header["mime"]), int(header["seq"]), int(header["width"]), int(header["height"]),
                          str(header["source"]), written, None if capture_age is None else max(0.0, float(capture_age)))
        except (KeyError, TypeError, ValueError):
            self.rejected += 1
            return
        if not math.isfinite(written) or frame.mime not in ("image/jpeg", "image/bmp", "image/png"):
            self.rejected += 1
            return
        if self.frame is None or frame.seq != self.frame.seq:
            self.times.append(written)
        self.frame = frame

    def latest(self):
        with self.lock:
            self._refresh()
            frame = self.frame
            if frame is None:
                return None
            # A writer clock in the future (other boot, wrong clock) counts as unknown age, not fresh.
            since = self.clock() - frame.received
            if since < -0.05:
                return frame, math.inf
            return frame, max(0.0, since) + (frame.capture_age or 0.0)

    def stats(self):
        item = self.latest()
        with self.lock:
            times = list(self.times)
            rejected = self.rejected
        fps = (len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 and times[-1] > times[0] else 0.0
        if item is None:
            return dict(available=False, fps=0.0, rejected=rejected, stale_after=STALE_AFTER)
        frame, age = item
        return dict(available=age <= STALE_AFTER, source=frame.source, seq=frame.seq, mime=frame.mime,
                    width=frame.width, height=frame.height, bytes=len(frame.data), fps=round(fps, 2),
                    age=round(age, 4) if math.isfinite(age) else None,
                    capture_age_known=frame.capture_age is not None, rejected=rejected, stale_after=STALE_AFTER)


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


PHOTO_EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/bmp": "bmp"}
PHOTO_NAME = __import__("re").compile(r"^photo-(\d{4})\.(jpg|png|bmp)$")


class PhotoStore:
    """Bounded store for photos taken through drone.photo().

    Only frames fresher than STALE_AFTER are saved, so a photo always shows what the
    camera saw at that moment. Count and size limits stop a student loop from filling
    the disk; the oldest photo is never silently overwritten (the request fails).
    """

    def __init__(self, directory, max_count=200, max_bytes=60_000_000):
        self.directory = os.path.abspath(directory)
        os.makedirs(self.directory, exist_ok=True)
        self.max_count = max_count
        self.max_bytes = max_bytes
        self.lock = threading.Lock()
        self.items = []
        self.used = 0

    def take(self, video, position=None):
        from .core import FlightError
        item = video.latest() if video is not None else None
        if item is None:
            raise FlightError("NO_CAMERA_FRAME", "No camera frame available for a photo")
        frame, age = item
        if not math.isfinite(age) or age > STALE_AFTER:
            raise FlightError("PHOTO_STALE", "Latest camera frame is too old for a photo")
        extension = PHOTO_EXTENSIONS.get(frame.mime)
        if extension is None:
            raise FlightError("PHOTO_FORMAT", "Unsupported camera frame format")
        with self.lock:
            if len(self.items) >= self.max_count or self.used + len(frame.data) > self.max_bytes:
                raise FlightError("PHOTO_CAPACITY", "Photo storage limit reached")
            index = len(self.items) + 1
            name = "photo-%04d.%s" % (index, extension)
            path = os.path.join(self.directory, name)
            with open(path + ".part", "wb") as handle:
                handle.write(frame.data)
            os.replace(path + ".part", path)
            record = dict(name=name, index=index, mime=frame.mime, width=frame.width, height=frame.height,
                          bytes=len(frame.data), frame_seq=frame.seq, source=frame.source,
                          age=round(age, 3), position=position)
            self.items.append(record)
            self.used += len(frame.data)
            return dict(record)

    def read(self, name):
        if not isinstance(name, str) or not PHOTO_NAME.match(name):
            return None
        with self.lock:
            record = next((item for item in self.items if item["name"] == name), None)
        if record is None:
            return None
        with open(os.path.join(self.directory, name), "rb") as handle:
            return record, handle.read()

    def list(self):
        with self.lock:
            return [dict(item) for item in self.items]
