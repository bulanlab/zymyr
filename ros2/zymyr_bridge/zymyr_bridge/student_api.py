"""ROS 2 interface for university students ("Pro" level).

Students write their own rclpy nodes against plain ROS 2 messages. Every request is
forwarded to the ZYMYR mission service through the normal SDK session, so the
supervisor keeps enforcing the geofence, speed, height, lease, deadlines and the
emergency latch. This node never talks to PX4 directly.

Interfaces (all under /zymyr/student):
  services  takeoff, land, stop            std_srvs/Trigger
  topic in  goal                           geometry_msgs/PoseStamped (frame "map", metres)
  topics    pose (PoseStamped, 10 Hz), battery (sensor_msgs/BatteryState),
  out       state (std_msgs/String JSON), result (std_msgs/String JSON per request)
"""
import json
import math
import threading
import time

from zymyr import Drone, FlightError


class StudentApi:
    """ROS-free core: one SDK session, one command at a time."""

    def __init__(self, drone, takeoff_height=0.8, speed=0.3):
        self.drone = drone
        self.takeoff_height = takeoff_height
        self.speed = speed
        self.busy = threading.Lock()

    def _run(self, name, call):
        if not self.busy.acquire(blocking=False):
            return dict(request=name, ok=False, code="BUSY", message="Another command is still running")
        try:
            position = call()
            out = dict(request=name, ok=True)
            if position is not None:
                out["position"] = dict(x=position.x, y=position.y, z=position.z, yaw=position.yaw)
            return out
        except FlightError as exc:
            return dict(request=name, ok=False, code=exc.code, message=str(exc))
        finally:
            self.busy.release()

    def takeoff(self):
        return self._run("takeoff", lambda: self.drone.takeoff(self.takeoff_height))

    def land(self):
        return self._run("land", self.drone.land)

    def stop(self):
        # Never blocked by a running command: stop must always get through.
        try:
            self.drone.emergency_stop()
            return dict(request="stop", ok=True)
        except FlightError as exc:
            return dict(request="stop", ok=False, code=exc.code, message=str(exc))

    def goal(self, x, y, z, frame_id="map"):
        if frame_id not in ("map", ""):
            return dict(request="goal", ok=False, code="FRAME", message="Use frame_id 'map'")
        return self._run("goal", lambda: self.drone.navigate(x, y, z, speed=self.speed))

    def telemetry(self):
        return self.drone.get_telemetry()


def yaw_quaternion(yaw):
    return (0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2))


def main(args=None):
    import sys
    import rclpy
    from rclpy.callback_groups import ReentrantCallbackGroup
    from rclpy.executors import MultiThreadedExecutor
    from rclpy.node import Node
    from geometry_msgs.msg import PoseStamped
    from sensor_msgs.msg import BatteryState
    from std_msgs.msg import String
    from std_srvs.srv import Trigger

    rclpy.init(args=sys.argv if args is None else args)
    node = Node("zymyr_student_api")
    height = float(node.declare_parameter("takeoff_height", 0.8).value)
    speed = float(node.declare_parameter("speed", 0.3).value)
    group = ReentrantCallbackGroup()
    pose_pub = node.create_publisher(PoseStamped, "/zymyr/student/pose", 10)
    battery_pub = node.create_publisher(BatteryState, "/zymyr/student/battery", 10)
    state_pub = node.create_publisher(String, "/zymyr/student/state", 10)
    result_pub = node.create_publisher(String, "/zymyr/student/result", 10)

    with Drone() as drone:
        api = StudentApi(drone, height, speed)

        def report(result):
            result_pub.publish(String(data=json.dumps(result)))
            return result

        def service(handler):
            def callback(_request, response):
                result = report(handler())
                response.success = bool(result["ok"])
                response.message = result.get("code", "OK") if not result["ok"] else "OK"
                return response
            return callback

        node.create_service(Trigger, "/zymyr/student/takeoff", service(api.takeoff), callback_group=group)
        node.create_service(Trigger, "/zymyr/student/land", service(api.land), callback_group=group)
        node.create_service(Trigger, "/zymyr/student/stop", service(api.stop), callback_group=group)

        def on_goal(msg):
            p = msg.pose.position
            threading.Thread(target=lambda: report(api.goal(p.x, p.y, p.z, msg.header.frame_id)), daemon=True).start()
        node.create_subscription(PoseStamped, "/zymyr/student/goal", on_goal, 10, callback_group=group)

        def tick():
            try:
                t = api.telemetry()
            except FlightError as exc:
                state_pub.publish(String(data=json.dumps(dict(ok=False, code=exc.code))))
                return
            stamp = node.get_clock().now().to_msg()
            if t.valid and t.fresh:
                pose = PoseStamped()
                pose.header.stamp = stamp
                pose.header.frame_id = "map"
                pose.pose.position.x, pose.pose.position.y, pose.pose.position.z = t.x, t.y, t.z
                q = yaw_quaternion(t.yaw)
                pose.pose.orientation.x, pose.pose.orientation.y, pose.pose.orientation.z, pose.pose.orientation.w = q
                pose_pub.publish(pose)
            battery = BatteryState()
            battery.header.stamp = stamp
            battery.percentage = float(t.battery)
            battery.present = True
            battery_pub.publish(battery)
            state_pub.publish(String(data=json.dumps(dict(ok=True, state=t.state, armed=t.armed, landed=t.landed,
                                                        fresh=t.fresh, valid=t.valid))))
        node.create_timer(0.1, tick, callback_group=group)

        executor = MultiThreadedExecutor(num_threads=4)
        executor.add_node(node)
        try:
            executor.spin()
        except KeyboardInterrupt:
            pass
        finally:
            # Leaving the Drone context requests landing if still airborne.
            node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()
            time.sleep(0)


if __name__ == "__main__":
    main()
