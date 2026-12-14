"""Pro example: fly a square from your own ROS 2 node.

Run on the drone (or in the simulator container) next to the student API:
    ros2 run zymyr_bridge student_api
    python3 ros2_square.py
The supervisor still checks every goal; a goal outside the cage is refused.
"""
import json
import time

import rclpy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String
from std_srvs.srv import Trigger

SQUARE = [(0.6, 0.0), (0.6, 0.6), (0.0, 0.6), (0.0, 0.0)]
HEIGHT = 0.8


def main():
    rclpy.init()
    node = rclpy.create_node("my_square")
    goal_pub = node.create_publisher(PoseStamped, "/zymyr/student/goal", 10)
    results = []
    node.create_subscription(String, "/zymyr/student/result", lambda m: results.append(json.loads(m.data)), 10)

    def call(name):
        client = node.create_client(Trigger, "/zymyr/student/" + name)
        client.wait_for_service(timeout_sec=30)
        future = client.call_async(Trigger.Request())
        rclpy.spin_until_future_complete(node, future, timeout_sec=120)
        print(name, future.result().success, future.result().message)

    def fly_to(x, y):
        before = len(results)
        msg = PoseStamped()
        msg.header.frame_id = "map"
        msg.pose.position.x, msg.pose.position.y, msg.pose.position.z = x, y, HEIGHT
        goal_pub.publish(msg)
        deadline = time.monotonic() + 60
        while len(results) == before and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=0.1)
        print("goal", x, y, results[-1] if len(results) > before else "no answer")

    call("takeoff")
    for x, y in SQUARE:
        fly_to(x, y)
    call("land")
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
