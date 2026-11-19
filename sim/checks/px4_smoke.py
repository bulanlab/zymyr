"""Verify live PX4 SITL telemetry without sending flight commands."""

from functools import partial
from time import monotonic

import rclpy
from px4_msgs.msg import EstimatorStatusFlags, SensorCombined
from rclpy.qos import qos_profile_sensor_data
from zymyr_bridge.backend import topic


def main() -> int:
    imu_topic = topic("out", "sensor_combined", SensorCombined)
    estimator_topic = topic("out", "estimator_status_flags", EstimatorStatusFlags)
    last_stamp = {imu_topic: 0, estimator_topic: 0}
    samples = dict.fromkeys(last_stamp, 0)
    gnss_fused = False

    def receive(topic, message):
        nonlocal gnss_fused
        if message.timestamp > last_stamp[topic]:
            last_stamp[topic] = message.timestamp
            samples[topic] += 1
        if topic == estimator_topic:
            gnss_fused |= message.cs_gnss_pos or message.cs_gnss_vel

    rclpy.init()
    node = rclpy.create_node("zymyr_px4_smoke")
    try:
        node.create_subscription(
            SensorCombined, imu_topic, partial(receive, imu_topic), qos_profile_sensor_data
        )
        node.create_subscription(
            EstimatorStatusFlags,
            estimator_topic,
            partial(receive, estimator_topic),
            qos_profile_sensor_data,
        )
        deadline = monotonic() + 90
        while monotonic() < deadline and min(samples.values()) < 2:
            rclpy.spin_once(node, timeout_sec=0.25)

        if min(samples.values()) < 2:
            print(f"Timed out waiting for advancing PX4 timestamps: {samples}", flush=True)
            return 1
        if gnss_fused:
            print("PX4 reported GNSS fusion in the GPS-denied profile.", flush=True)
            return 1
        print(f"Live PX4 telemetry received without GNSS fusion: {samples}", flush=True)
        return 0
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
