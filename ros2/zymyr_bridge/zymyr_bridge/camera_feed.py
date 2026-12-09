"""Downward camera frames for the browser video view (viewing only).

Subscribes to the same /zymyr/down/image topic as vision_node, downsamples,
JPEG-encodes at a bounded rate and keeps only the latest frame in memory.
Control and localisation never read these frames. ROS imports are deferred
so the encoder can be unit-tested without ROS 2.
"""
import threading
import time
import cv2
import numpy as np
from zymyr.video import FrameBuffer

ENCODINGS = {"rgb8": 3, "bgr8": 3, "mono8": 1}


def encode_image(msg, max_width=640, quality=70):
    """sensor_msgs/Image-like object -> (jpeg_bytes, width, height) or None."""
    channels = ENCODINGS.get(msg.encoding)
    if not channels or msg.width <= 0 or msg.height <= 0 or msg.step < msg.width * channels:
        return None
    data = bytes(msg.data)
    if len(data) < msg.height * msg.step:
        return None
    rows = np.frombuffer(data, dtype=np.uint8, count=msg.height * msg.step).reshape(msg.height, msg.step)
    frame = rows[:, :msg.width * channels].reshape(msg.height, msg.width, channels)
    if msg.encoding == "rgb8":
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
    elif channels == 1:
        frame = frame[:, :, 0]
    if msg.width > max_width:
        height = max(1, round(msg.height * max_width / msg.width))
        frame = cv2.resize(frame, (max_width, height), interpolation=cv2.INTER_AREA)
    ok, jpeg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        return None
    return jpeg.tobytes(), frame.shape[1], frame.shape[0]


class CameraFeed:
    def __init__(self, topic="/zymyr/down/image", max_fps=10.0, max_width=640):
        import rclpy
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import qos_profile_sensor_data
        from sensor_msgs.msg import Image
        if not rclpy.ok():
            rclpy.init()
        self.buffer = FrameBuffer()
        self.period = 1.0 / max_fps
        self.max_width = max_width
        self.last = 0.0
        self.node = rclpy.create_node("zymyr_camera_feed")
        self.node.create_subscription(Image, topic, self.image, qos_profile_sensor_data)
        self.executor = SingleThreadedExecutor()
        self.executor.add_node(self.node)
        self.thread = threading.Thread(target=self.executor.spin, daemon=True)
        self.thread.start()

    def image(self, msg):
        now = time.monotonic()
        if now - self.last < self.period:
            return
        self.last = now
        encoded = encode_image(msg, self.max_width)
        if encoded is None:
            return
        stamp = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec
        # Same clock comparison as vision_node, taken after encoding so the
        # reported age includes it; implausible values become "unknown".
        age = (self.node.get_clock().now().nanoseconds - stamp) / 1e9 if stamp else None
        data, width, height = encoded
        self.buffer.publish(data, "image/jpeg", width, height, "ros:/zymyr/down/image", age)

    def latest(self):
        return self.buffer.latest()

    def stats(self):
        return self.buffer.stats()
