"""Keep the PX4/Gazebo stack up for the browser acceptance (M07) and judge it independently.

Runs inside the SITL container (started by tools/run_acceptance.py). It waits for a
healthy stack, records Gazebo's own model pose for the whole browser session, and when
the browser runner creates logs/web/done it checks that the aircraft really ended on
the ground and still. The browser cannot reach ROS, so this is the independent judge
of "confirmed landings" for M07.
"""
import json
import math
import os
from pathlib import Path
import sys
import threading
import time

from sim.checks.ready import wait_ready

WEB = Path("/opt/zymyr/logs/web")


def main():
    WEB.mkdir(parents=True, exist_ok=True)
    wait_ready()
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from tf2_msgs.msg import TFMessage
    rclpy.init()
    node = rclpy.create_node("zymyr_web_observer")
    truth = []

    def pose(msg):
        for t in msg.transforms:
            if "x500_flow" in t.child_frame_id and "::" not in t.child_frame_id:
                p = t.transform.translation
                truth.append((time.monotonic(), p.x, p.y, p.z))

    node.create_subscription(TFMessage, "/zymyr/truth", pose, qos_profile_sensor_data)
    executor = rclpy.executors.SingleThreadedExecutor()
    executor.add_node(node)
    threading.Thread(target=executor.spin, daemon=True).start()
    deadline = time.monotonic() + 10
    while not truth and time.monotonic() < deadline:
        time.sleep(.1)
    if not truth:
        raise SystemExit("No Gazebo pose for the browser acceptance")
    ground_z = truth[-1][3]
    (WEB / "ready").write_text(json.dumps(dict(ground_z=ground_z)))
    deadline = time.monotonic() + 45 * 60
    while not (WEB / "done").exists():
        if time.monotonic() > deadline:
            raise SystemExit("Browser acceptance did not finish")
        time.sleep(.5)
    time.sleep(3)
    now = time.monotonic()
    recent = [s for s in truth if s[0] >= now - 2]
    airborne = [s for s in truth if s[3] > ground_z + .3]
    summary = dict(samples=len(truth), ground_z=round(ground_z, 3),
                   flights_seen=bool(airborne), max_model_z=round(max(s[3] for s in truth), 3),
                   final=[round(v, 3) for v in truth[-1][1:]],
                   final_on_ground=bool(recent) and all(abs(s[3] - ground_z) < .05 for s in recent),
                   final_still=bool(recent) and max(math.hypot(s[1] - recent[0][1], s[2] - recent[0][2]) for s in recent) < .02)
    (WEB / "truth-summary.json").write_text(json.dumps(summary, indent=2))
    print("WEB TRUTH", json.dumps(summary), flush=True)
    ok = summary["flights_seen"] and summary["final_on_ground"] and summary["final_still"]
    executor.shutdown()
    node.destroy_node()
    rclpy.shutdown()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
