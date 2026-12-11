"""Downward camera frames for the browser video view (viewing only).

Runs as its OWN process (``ros2 run zymyr_bridge camera`` or
``python3 -m zymyr_bridge.camera_feed``), never inside the flight-control
process: image messages are large and their deserialisation would compete for
the interpreter with the supervisor and PX4 backend. It subscribes to the same
/zymyr/down/image topic as vision_node, downsamples, JPEG-encodes at a bounded
rate and atomically replaces one file in a RAM directory. zymyr-server reads it
with ``--video-dir``. Control and localisation never read these frames.
ROS imports are deferred so the encoder can be unit-tested without ROS 2.
"""
import argparse
import os
import sys
import time
import cv2
import numpy as np
from zymyr.video import write_frame_file

ENCODINGS = {"rgb8": 3, "bgr8": 3, "mono8": 1}
DEFAULT_DIR = "/dev/shm/zymyr-video"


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


class FrameWriter:
    """Rate-limited encoder/writer, independent of ROS for testing."""

    def __init__(self, directory, max_fps=10.0, max_width=640, clock=time.monotonic):
        os.makedirs(directory, mode=0o755, exist_ok=True)
        self.directory = directory
        self.period = 1.0 / max_fps
        self.max_width = max_width
        self.clock = clock
        self.last = -float("inf")
        self.seq = 0

    def offer(self, msg, age_of):
        """Encode and write msg unless rate-limited. age_of(msg) -> seconds or None."""
        now = self.clock()
        if now - self.last < self.period:
            return False
        self.last = now
        encoded = encode_image(msg, self.max_width)
        if encoded is None:
            return False
        data, width, height = encoded
        self.seq += 1
        # Age measured after encoding so it includes the encoding time.
        write_frame_file(self.directory, data, "image/jpeg", width, height, "ros:/zymyr/down/image",
                         self.seq, age_of(msg), self.clock)
        return True


class CameraFeed:
    def __init__(self, directory=DEFAULT_DIR, topic="/zymyr/down/image", max_fps=10.0, max_width=640):
        import rclpy
        from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
        from sensor_msgs.msg import Image
        self.rclpy = rclpy
        if not rclpy.ok():
            rclpy.init()
        self.writer = FrameWriter(directory, max_fps, max_width)
        self.node = rclpy.create_node("zymyr_camera_feed")
        # Reliable like vision_node: best-effort delivery dropped most large RGB frames in
        # SITL. Depth 1 keeps only the newest frame; this process never feeds flight control.
        self.node.create_subscription(Image, topic, self.image, QoSProfile(
            depth=1, reliability=ReliabilityPolicy.RELIABLE, history=HistoryPolicy.KEEP_LAST))

    def age(self, msg):
        stamp = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec
        # Same clock comparison as vision_node; implausible values become "unknown".
        age = (self.node.get_clock().now().nanoseconds - stamp) / 1e9 if stamp else None
        return age if age is not None and -0.05 <= age <= 10 else None

    def image(self, msg):
        self.writer.offer(msg, self.age)

    def spin(self):
        self.rclpy.spin(self.node)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the latest downward camera frame for zymyr-server --video-dir")
    parser.add_argument("--dir", default=os.environ.get("ZYMYR_VIDEO_DIR", DEFAULT_DIR))
    parser.add_argument("--topic", default="/zymyr/down/image")
    parser.add_argument("--fps", type=float, default=10.0)
    parser.add_argument("--width", type=int, default=640)
    if argv is None:
        # Accept ROS arguments (e.g. --ros-args -p use_sim_time:=true) after our own.
        import rclpy
        from rclpy.utilities import remove_ros_args
        rclpy.init(args=sys.argv)
        argv = remove_ros_args(sys.argv)[1:]
    args = parser.parse_args(argv)
    if not (0.5 <= args.fps <= 30 and 64 <= args.width <= 1920):
        parser.error("fps must be 0.5-30 and width 64-1920")
    feed = CameraFeed(args.dir, args.topic, args.fps, args.width)
    try:
        feed.spin()
    finally:
        feed.node.destroy_node()
        if feed.rclpy.ok():
            feed.rclpy.shutdown()


if __name__ == "__main__":
    main()
