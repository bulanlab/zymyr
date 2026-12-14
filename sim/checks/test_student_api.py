"""M10: university-level ROS 2 interface against real PX4 SITL.

A student's ROS 2 tools (here the standard ros2 CLI) take off, send a PoseStamped goal
and land through /zymyr/student/*. Gazebo's model pose is the judge. A goal outside the
cage must be refused by the supervisor and the drone must not move toward it.
"""
import os
import signal
import subprocess
import time

import pytest

pytestmark = pytest.mark.sitl
if os.environ.get("ZYMYR_SITL") != "1":
    pytest.skip("Requires the Docker PX4/Gazebo stack", allow_module_level=True)

from sim.checks.test_safety import (confirm_landed_and_disarmed, observer, ready_at_origin,  # noqa: F401
                                    record, wait_until)


def ros2(*args, timeout=60):
    result = subprocess.run(["ros2", *args], capture_output=True, text=True, timeout=timeout)
    return result.returncode, result.stdout + result.stderr


def call(name, timeout=150):
    return ros2("service", "call", "/zymyr/student/" + name, "std_srvs/srv/Trigger", timeout=timeout)


def goal(x, y, z):
    return ros2("topic", "pub", "-w", "1", "--once", "/zymyr/student/goal", "geometry_msgs/msg/PoseStamped",
                "{header: {frame_id: map}, pose: {position: {x: %s, y: %s, z: %s}}}" % (x, y, z), timeout=60)


def near(obs, x, y, tol):
    s = obs["truth"][-1]
    return abs(s[2] - x) < tol and abs(s[3] - y) < tol


def test_m10_student_ros2_api(observer):
    ground_z = ready_at_origin(observer)
    node = subprocess.Popen(["ros2", "run", "zymyr_bridge", "student_api"],
                            stdout=open("/opt/zymyr/logs/student_api.log", "ab"), stderr=subprocess.STDOUT,
                            start_new_session=True)
    evidence = {}
    try:
        wait_until(lambda: "/zymyr/student/takeoff" in ros2("service", "list")[1], 90,
                   "student API services did not appear", period=1)
        code, out = call("takeoff")
        assert code == 0 and "success=True" in out, out
        # Map z counts from the floor to the body (0.22 m on the ground), so a 0.8 m takeoff
        # lifts the model origin by about 0.58 m in Gazebo.
        wait_until(lambda: observer["truth"][-1][4] > ground_z + .45, 60, "Gazebo did not show the takeoff")
        evidence["takeoff_z"] = round(observer["truth"][-1][4] - ground_z, 3)

        code, out = goal(0.3, 0.3, 0.8)
        assert code == 0, out
        wait_until(lambda: near(observer, .3, .3, .12), 90, "Gazebo did not reach the ROS 2 goal")
        time.sleep(2)
        evidence["goal_reached"] = [round(v, 3) for v in observer["truth"][-1][2:5]]

        # Outside the cage: refused by the supervisor, the drone holds position.
        code, out = goal(5.0, 0.3, 0.8)
        assert code == 0, out
        started = time.monotonic()
        while time.monotonic() - started < 6:
            assert near(observer, .3, .3, .15), "drone moved toward a goal outside the cage"
            time.sleep(.2)
        evidence["outside_goal_held"] = [round(v, 3) for v in observer["truth"][-1][2:5]]

        code, out = call("land")
        assert code == 0 and "success=True" in out, out
        confirm_landed_and_disarmed(observer, ground_z)
        evidence["landed"] = True
    finally:
        os.killpg(node.pid, signal.SIGTERM)
        try:
            node.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(node.pid, signal.SIGKILL)
    record("M10_student_ros2", evidence)
