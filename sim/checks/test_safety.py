"""Real SITL acceptance for frames, failures and interfaces (START_HERE.ru.md M01-M09).

Every check here runs against PX4 + Gazebo. The independent observer is Gazebo's own
model pose (/zymyr/truth); supervisor or command results are never taken as proof that
something physically happened. No limit, timeout or failsafe is relaxed for these
tests. Measurements are written to /opt/zymyr/logs/acceptance-m/*.json and printed.
"""
import json
import math
import os
from pathlib import Path
import re
import signal
import statistics
import subprocess
import threading
import time
import urllib.request

import pytest

pytestmark = pytest.mark.sitl
if os.environ.get("ZYMYR_SITL") != "1":
    pytest.skip("Requires the Docker PX4/Gazebo stack", allow_module_level=True)

import rclpy
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String
from tf2_msgs.msg import TFMessage

from zymyr import Drone, FlightError
from zymyr.core import Limits
from sim.checks.ready import wait_ready
from sim.checks.test_missions import body_offset, prepare_origin, wait_for_steady_observer

PX4_BIN = "/opt/px4/build/px4_sitl_default/bin"
SYSTEM_EXEC = "/opt/zymyr/sim/container/system-exec.sh"
EVIDENCE = Path("/opt/zymyr/logs/acceptance-m")
CONTROL = Path("/opt/zymyr/logs/supervisor-control")
LIMITS = Limits()
WALL = 2.075          # inner face of the cage walls (tools/generate_world.py)
ARM_RADIUS = 0.36     # x500 rotor tip radius from the model origin, conservative


# ---------------------------------------------------------------- helpers

def record(name, data):
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / (name + ".json")).write_text(json.dumps(data, indent=2, default=str))
    print("ACCEPTANCE", name, json.dumps(data, default=str))


def px4(*args, timeout=15):
    result = subprocess.run([SYSTEM_EXEC, PX4_BIN + "/px4-" + args[0], *args[1:]],
                            capture_output=True, text=True, timeout=timeout)
    return result.returncode, result.stdout + result.stderr


def vehicle_status():
    _, out = px4("listener", "vehicle_status", "-n", "1")
    fields = {}
    for key in ("arming_state", "nav_state"):
        match = re.search(r"\b" + key + r":\s*(\d+)", out)
        fields[key] = int(match.group(1)) if match else None
    return fields


ARMED = 2          # vehicle_status.ARMING_STATE_ARMED
NAV_AUTO_LOITER = 4
NAV_AUTO_LAND = 18
NAV_OFFBOARD = 14


def control():
    return Drone()


def status():
    return control()._request("status")


def yaw_of(q):
    return math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))


def angle_diff(a, b):
    return (a - b + math.pi) % (2 * math.pi) - math.pi


@pytest.fixture(scope="module")
def observer():
    """Gazebo model pose with simulation stamps, plus published camera poses."""
    rclpy.init()
    node = rclpy.create_node("zymyr_safety_observer")
    truth = []      # (wall, sim, x, y, z, yaw)
    legacy = []     # (wall, x, y, z) for the shared mission helpers
    visions = []    # (wall, message)

    def pose(msg):
        for t in msg.transforms:
            if "x500_flow" in t.child_frame_id and "::" not in t.child_frame_id:
                p, q = t.transform.translation, t.transform.rotation
                sim = t.header.stamp.sec + t.header.stamp.nanosec / 1e9 if t.header.stamp.sec else None
                if sim is None:
                    sim = msg.transforms[0].header.stamp.sec + msg.transforms[0].header.stamp.nanosec / 1e9
                now = time.monotonic()
                truth.append((now, sim, p.x, p.y, p.z, yaw_of(q)))
                legacy.append((now, p.x, p.y, p.z))

    node.create_subscription(TFMessage, "/zymyr/truth", pose, qos_profile_sensor_data)
    node.create_subscription(String, "/zymyr/vision", lambda m: visions.append((time.monotonic(), json.loads(m.data))), 10)
    executor = rclpy.executors.SingleThreadedExecutor()
    executor.add_node(node)
    worker = threading.Thread(target=executor.spin, daemon=True)
    worker.start()
    yield dict(truth=truth, legacy=legacy, visions=visions)
    executor.shutdown()
    worker.join(timeout=3)
    node.destroy_node()
    rclpy.shutdown()


def ready_at_origin(obs):
    # A previous check may have ended latched on the ground; the operator resets first.
    try:
        control()._request("reset")
    except FlightError:
        pass
    prepare_origin((obs["legacy"],))
    wait_for_steady_observer(obs["legacy"])
    return obs["truth"][-1][4]   # ground model z


def window(obs, started, ended=None):
    ended = ended if ended is not None else time.monotonic()
    return [s for s in obs["truth"] if started <= s[0] <= ended]


def wait_until(predicate, timeout, message, period=.1):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(period)
    pytest.fail(message)


def landed_by_truth(obs, ground_z, span=1.0):
    """Model back on the ground (within 5 cm) and still for `span` wall seconds."""
    now = time.monotonic()
    recent = [s for s in obs["truth"] if s[0] >= now - span]
    return (len(recent) >= 3 and now - recent[-1][0] < .5
            and all(abs(s[4] - ground_z) < .05 for s in recent)
            and max(s[2] for s in recent) - min(s[2] for s in recent) < .02
            and max(s[3] for s in recent) - min(s[3] for s in recent) < .02)


def confirm_landed_and_disarmed(obs, ground_z, timeout=150):
    """Independent landing proof: Gazebo pose on the ground and PX4 disarmed."""
    wait_until(lambda: landed_by_truth(obs, ground_z), timeout, "Gazebo pose did not show a landing")
    wait_until(lambda: vehicle_status()["arming_state"] not in (ARMED, None), 30, "PX4 did not disarm")


def max_horizontal_speed(samples, span=.3):
    """Maximum horizontal speed in simulated time, differenced over >= span seconds."""
    best = 0.
    j = 0
    for i in range(len(samples)):
        while j < i and samples[i][1] - samples[j + 1][1] >= span:
            j += 1
        dt = samples[i][1] - samples[j][1]
        if dt >= span:
            best = max(best, math.hypot(samples[i][2] - samples[j][2], samples[i][3] - samples[j][3]) / dt)
    return best


def max_vertical_speed(samples, span=.3):
    up = down = 0.
    j = 0
    for i in range(len(samples)):
        while j < i and samples[i][1] - samples[j + 1][1] >= span:
            j += 1
        dt = samples[i][1] - samples[j][1]
        if dt >= span:
            v = (samples[i][4] - samples[j][4]) / dt
            up, down = max(up, v), max(down, -v)
    return up, down


# ---------------------------------------------------------------- M01

def test_m01_frames_yaw_and_vision_latency(observer):
    """ENU directions, yaw convention and the map frame agree with Gazebo; vision age is measured."""
    ground_z = ready_at_origin(observer)
    offset = body_offset()
    started = time.monotonic()
    with Drone() as drone:
        drone.takeoff(.8)
        drone.navigate(.3, -.3, .8, speed=.3)
        time.sleep(2)
        hover_a = time.monotonic()
        estimate_a = drone.get_position()
        truth_a = observer["truth"][-1]
        drone.set_yaw(math.pi / 2)
        time.sleep(2)
        estimate_b = drone.get_position()
        truth_b = observer["truth"][-1]
        drone.set_yaw(0)
        drone.navigate(0, 0, .8, speed=.3)
        drone.land()
    ended = time.monotonic()
    confirm_landed_and_disarmed(observer, ground_z)
    visions = [m for t, m in observer["visions"] if started <= t <= ended]
    ages = sorted(m["age"] for m in visions)
    # Compare vision positions with Gazebo at the same wall moment during the steady hover.
    errors = []
    for t, m in observer["visions"]:
        if hover_a - 1.5 <= t <= hover_a:
            near = min(observer["truth"], key=lambda s: abs(s[0] - t))
            if abs(near[0] - t) < .2:
                errors.append(math.hypot(m["position"][0] - near[2], m["position"][1] - near[3]))
    data = dict(
        commanded=(.3, -.3, .8),
        truth_xy=(round(truth_a[2], 3), round(truth_a[3], 3)),
        truth_body_z=round(truth_a[4] + offset, 3),
        estimate=(round(estimate_a.x, 3), round(estimate_a.y, 3), round(estimate_a.z, 3)),
        estimate_minus_truth_xy=round(math.hypot(estimate_a.x - truth_a[2], estimate_a.y - truth_a[3]), 3),
        yaw_commanded=round(math.pi / 2, 3), yaw_truth=round(truth_b[5], 3), yaw_estimate=round(estimate_b.yaw, 3),
        vision_messages=len(visions),
        vision_age_s=dict(p50=round(statistics.median(ages), 3), p95=round(ages[int(.95 * (len(ages) - 1))], 3),
                          max=round(ages[-1], 3)) if ages else None,
        vision_vs_truth_xy_m=dict(median=round(statistics.median(errors), 3), max=round(max(errors), 3)) if errors else None)
    record("M01_frames_and_latency", data)
    # ENU: +x east and -y south in the Gazebo world as commanded in the SDK.
    assert math.hypot(truth_a[2] - .3, truth_a[3] + .3) <= LIMITS.tolerance + .05, data
    assert abs(truth_a[4] + offset - .8) <= LIMITS.tolerance + .05, data
    assert data["estimate_minus_truth_xy"] <= .1, data
    # SDK yaw is ENU (counter-clockwise from +x); Gazebo must agree.
    assert abs(angle_diff(truth_b[5], math.pi / 2)) <= .2, data
    assert abs(angle_diff(estimate_b.yaw, truth_b[5])) <= .15, data
    assert ages and ages[-1] <= .3, data          # vision_node drops older frames
    assert errors and statistics.median(errors) <= .06, data


# ---------------------------------------------------------------- M06

def gazebo_led_color():
    result = subprocess.run([SYSTEM_EXEC, "gz", "service", "-s", "/world/zymyr_cage/scene/info",
                             "--reqtype", "gz.msgs.Empty", "--reptype", "gz.msgs.Scene",
                             "--timeout", "3000", "--req", ""], capture_output=True, text=True, timeout=10)
    text = result.stdout
    index = text.find('name: "zymyr_led"')
    if index < 0:
        return None
    block = text[index:]
    match = re.search(r"ambient\s*\{([^}]*)\}", block)
    if not match:
        return None
    values = dict(re.findall(r"\b([rgba]):\s*([-0-9.eE]+)", match.group(1)))
    return tuple(round(float(values.get(c, 0)), 2) for c in "rgb")


def test_m06_led_changes_gazebo_marker(observer):
    """The Gazebo marker really changes colour; an HTTP 'requested' is not enough."""
    ready_at_origin(observer)
    seen = {}
    with Drone() as drone:
        for color, rgb in (("red", (1, 0, 0)), ("green", (0, 1, 0)), ("blue", (0, 0, 1))):
            drone.set_led(color)
            seen[color] = wait_until(lambda: (gazebo_led_color() == rgb) and rgb, 20,
                                     "Gazebo LED did not turn " + color, period=.5)
        drone.set_led("off")
    record("M06_led", dict(colors=seen))


# ---------------------------------------------------------------- photo + video latency (P07/P09)

def test_photo_and_video_latency(observer):
    """drone.photo() saves a real camera frame of the map; video frame age is measured."""
    ground_z = ready_at_origin(observer)
    token = os.environ["ZYMYR_TOKEN"]
    camera = subprocess.Popen(["ros2", "run", "zymyr_bridge", "camera", "--fps", "2", "--dir", "/dev/shm/zymyr-video",
                               "--ros-args", "-p", "use_sim_time:=true"],
                              stdout=open("/opt/zymyr/logs/camera.log", "ab"), stderr=subprocess.STDOUT,
                              start_new_session=True)
    try:
        _photo_and_video(observer, ground_z, token)
    finally:
        os.killpg(camera.pid, signal.SIGTERM)
        camera.wait(timeout=20)


def _photo_and_video(observer, ground_z, token):
    import cv2
    import numpy as np

    def get(path):
        request = urllib.request.Request("http://127.0.0.1:8080" + path, headers={"Authorization": "Bearer " + token})
        with urllib.request.urlopen(request, timeout=3) as response:
            return dict(response.headers), response.read()

    def fresh_frame():
        try:
            headers, _ = get("/video/frame")
            return float(headers["X-Zymyr-Frame-Age-Ms"]) < 1000
        except OSError:
            return False

    wait_until(fresh_frame, 60, "Camera process produced no frame", period=.5)
    with Drone() as drone:
        drone.takeoff(.8)
        time.sleep(2)
        photo = drone.photo()
        ages, known = [], 0
        for _ in range(20):
            try:
                headers, _ = get("/video/frame")
                ages.append(float(headers["X-Zymyr-Frame-Age-Ms"]))
                known += headers.get("X-Zymyr-Capture-Age-Known") == "1"
            except OSError:
                pass
            time.sleep(.3)
        drone.land()
    confirm_landed_and_disarmed(observer, ground_z)
    headers, data = get("/photo/" + photo.name)
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    from zymyr.vision import MapDetector
    import json as _json
    markers = _json.loads(Path("/opt/zymyr/config/markers.json").read_text())["markers"]
    detector = MapDetector(markers)
    detector.process(image, np.array([[320., 0, 320], [0, 320., 240], [0, 0, 1]]), np.zeros(5))
    ids = np.array(detector.last_ids) if detector.last_ids else None
    found = sorted(int(i) for i in ids.flatten()) if ids is not None else []
    ages.sort()
    data = dict(photo=photo.name, size=(photo.width, photo.height), mime=photo.mime, frame_age_s=photo.age,
                position=photo.position.__dict__ if photo.position else None, markers_in_photo=found,
                video_frames=len(ages), capture_age_known=known,
                video_age_ms=dict(p50=ages[len(ages) // 2], p95=ages[int(.95 * (len(ages) - 1))], max=ages[-1]) if ages else None)
    record("P07_photo_and_video_latency", data)
    assert photo.mime == "image/jpeg" and photo.position is not None, data
    assert image is not None and image.shape[1] == photo.width, data
    assert found, data          # the photo shows the real marker map under the drone
    assert len(ages) >= 15 and known == len(ages) and ages[-1] <= 1000, data


# ---------------------------------------------------------------- M09

def test_m09_speed_braking_height_and_wall_margin(observer):
    """Measured in simulated time from Gazebo: speed, braking overshoot, 1.5 m height profile."""
    ground_z = ready_at_origin(observer)
    offset = body_offset()
    with Drone() as drone:
        drone.takeoff(.8)
        drone.navigate(-.6, 0, .8, speed=LIMITS.speed)
        leg_start = time.monotonic()
        drone.navigate(.6, 0, .8, speed=LIMITS.speed)
        time.sleep(3)
        leg_end = time.monotonic()
        drone.navigate(0, 0, .8, speed=LIMITS.speed)
        climb_start = time.monotonic()
        drone.navigate(0, 0, LIMITS.height, speed=LIMITS.speed)
        time.sleep(2)
        climb_peak = time.monotonic()
        drone.navigate(0, 0, .8, speed=LIMITS.speed)
        climb_end = time.monotonic()
        drone.land()
    confirm_landed_and_disarmed(observer, ground_z)
    leg = window(observer, leg_start, leg_end)
    climb = window(observer, climb_start, climb_end)
    overshoot = max(0., max(s[2] for s in leg) - .6)
    up, down = max_vertical_speed(climb)
    peak_body = max(s[4] for s in window(observer, climb_start, climb_peak)) + offset
    # Worst case anywhere in the geofence: fence edge + measured overshoot + rotor radius.
    worst_margin = WALL - (LIMITS.xmax + overshoot + ARM_RADIUS)
    data = dict(limit_speed=LIMITS.speed, max_horizontal_speed=round(max_horizontal_speed(leg), 3),
                braking_overshoot_m=round(overshoot, 3), final_error_m=round(abs(leg[-1][2] - .6), 3),
                limit_height=LIMITS.height, peak_body_height=round(peak_body, 3),
                max_climb_speed=round(up, 3), max_descent_speed=round(down, 3),
                px4_caps=dict(MPC_XY_VEL_MAX=.5, MPC_Z_VEL_MAX_UP=.5, MPC_Z_VEL_MAX_DN=.4),
                wall_inner_face=WALL, rotor_radius=ARM_RADIUS,
                worst_case_wall_margin_m=round(worst_margin, 3))
    record("M09_speed_and_boundaries", data)
    assert data["max_horizontal_speed"] <= LIMITS.speed * 1.1, data
    assert overshoot <= LIMITS.tolerance, data
    assert abs(peak_body - LIMITS.height) <= LIMITS.tolerance + .05 and peak_body <= 1.65, data
    assert up <= .55 and down <= .45, data
    assert worst_margin >= .1, data


# ---------------------------------------------------------------- M08

def test_m08_interrupted_and_empty_attempts_never_pass(observer):
    """An interrupted or empty attempt is not 'passed', and the report names the PX4 backend."""
    ground_z = ready_at_origin(observer)
    with Drone() as drone:
        empty = drone._request("attempt_report", lesson="01_first_takeoff", language="en")
    assert empty["assessment"]["status"] != "passed", empty
    assert empty["source"] == "PX4Backend", empty
    control()._request("reset")
    with Drone() as drone:
        drone.takeoff(.8)
        drone.emergency_stop()
        wait_until(lambda: (lambda s: s["landed"] and not s["armed"])(drone._request("status")), 150,
                   "Stopped attempt did not land")
        report = drone._request("attempt_report", lesson="01_first_takeoff", language="en")
    confirm_landed_and_disarmed(observer, ground_z)
    data = dict(empty=empty["assessment"], interrupted=report["assessment"], source=report["source"],
                issues=report["evidence"]["issues"], state=report["state"], reason=report["reason"])
    record("M08_attempt_reports", data)
    assert report["source"] == "PX4Backend", data
    assert report["assessment"]["status"] != "passed", data
    assert report["reason"] == "USER_STOP", data


# ---------------------------------------------------------------- M02

def vision_pids():
    out = subprocess.run(["pgrep", "-f", "zymyr_bridge/vision"], capture_output=True, text=True).stdout
    return [int(p) for p in out.split() if int(p) != os.getpid()]


def test_m02_lost_camera_observations_are_not_used_as_fresh(observer):
    """Pause the vision process mid-hover: no stale pose is published, no jump, safe outcome."""
    ground_z = ready_at_origin(observer)
    pids = vision_pids()
    assert pids, "vision process not found"
    with Drone() as drone:
        drone.takeoff(.8)
        time.sleep(2)
        paused_at = time.monotonic()
        for pid in pids:
            os.kill(pid, signal.SIGSTOP)
        try:
            time.sleep(1.5)
        finally:
            for pid in pids:
                os.kill(pid, signal.SIGCONT)
        resumed_at = time.monotonic()
        time.sleep(5)
        state = drone._request("status")
        outcome = "latched" if state["latched"] else "continued"
        if not state["latched"]:
            # Recovered without a reset: the flight must still be controllable.
            drone.navigate(0, 0, .8, speed=.3)
            drone.land()
        else:
            wait_until(lambda: (lambda s: s["landed"] and not s["armed"])(drone._request("status")), 150,
                       "Latched vision loss did not land")
    confirm_landed_and_disarmed(observer, ground_z)
    after = [m for t, m in observer["visions"] if t >= resumed_at]
    flight = window(observer, paused_at - 1, time.monotonic())
    data = dict(outcome=outcome, reason=state["reason"], paused_s=round(resumed_at - paused_at, 2),
                published_after_resume=len(after), max_age_after_resume=max((m["age"] for m in after), default=None),
                max_horizontal_speed_around_loss=round(max_horizontal_speed(flight), 3))
    record("M02_vision_loss", data)
    assert all(m["age"] <= .3 for m in after), data   # stale frames queued during the pause were dropped
    assert data["max_horizontal_speed_around_loss"] <= LIMITS.speed * 1.2, data   # no position jump
    if outcome == "latched":
        assert state["reason"] in ("POSITION_INVALID", "STALE_TELEMETRY"), data


# ---------------------------------------------------------------- M05

def test_m05_manual_takeover_is_not_overridden(observer):
    """A mode switch away from offboard by someone else is never undone automatically.

    Stand-in for an RC takeover: PX4's own Land mode selected outside the mission service.
    (Hold is not available here: PX4 requires a global position for it and this SITL has
    no GPS; Position mode needs an RC link, which is disabled.)"""
    ground_z = ready_at_origin(observer)
    with Drone() as drone:
        drone.takeoff(.8)
        code, out = px4("commander", "mode", "auto:land")
        state = wait_until(lambda: (lambda s: s["latched"] and s)(drone._request("status")), 15,
                           "Supervisor did not notice the takeover")
        with pytest.raises(FlightError) as refused:
            drone.navigate(.3, 0, .8)
        held = []
        while not landed_by_truth(observer, ground_z):
            held.append(vehicle_status()["nav_state"])
            if len(held) > 400:
                pytest.fail("PX4 Land mode did not land")
            time.sleep(.25)
        confirm_landed_and_disarmed(observer, ground_z)
    armed_states = [n for n in held if n is not None]
    data = dict(mode_command=out.strip()[-200:], reason=state["reason"], state=state["state"],
                refused=refused.value.code, nav_states_until_landed=sorted(set(armed_states)),
                samples=len(armed_states))
    record("M05_takeover", data)
    assert state["reason"] == "CONTROL_LOST" and state["state"] == "TAKEN_OVER", data
    assert refused.value.code == "STOP_LATCHED", data
    assert armed_states and NAV_OFFBOARD not in armed_states, data   # never taken back
    control()._request("reset")


# ---------------------------------------------------------------- M04

def battery():
    return status()["battery"]


def test_m04_empty_battery_on_ground_and_in_air(observer):
    """PX4's own battery failure injection: no takeoff on the ground; landing in the air.

    PX4 SITL must never see the EMERGENCY battery level while disarmed: commander then
    requests a system shutdown and blocks in `while (1) px4_usleep(1)` (Commander.cpp
    battery_status_check), which stops all PX4 telemetry. So the injected failure is
    removed as soon as the supervisor has reacted (BATTERY_LOW at 25 %), long before PX4's
    emergency level (about 5 %). The supervisor's latch makes the in-air landing proceed
    regardless; the landing is then confirmed independently."""
    ground_z = ready_at_origin(observer)
    injected = time.monotonic()
    try:
        code, out = px4("failure", "battery", "off")
        assert code == 0, out
        # PX4 drains the simulated battery in simulated time; at a real-time factor of 0.2-0.6
        # that took 12-13 s in earlier runs, so 15 s was too tight. The supervisor threshold
        # (25 %) is unchanged; only the wait for PX4 to report it is longer.
        wait_until(lambda: battery() < LIMITS.battery_min, 45, "Injected empty battery was not reported")
        with pytest.raises(FlightError) as refused:
            with Drone():
                pass
    finally:
        px4("failure", "battery", "ok")
    ground = dict(supervisor=refused.value.code, injected_wall_s=round(time.monotonic() - injected, 1))
    wait_until(lambda: battery() >= LIMITS.battery_min, 90, "Battery did not recover after injection")
    wait_ready()
    control()._request("reset")
    with Drone() as drone:
        drone.takeoff(.8)
        injected = time.monotonic()
        try:
            px4("failure", "battery", "off")
            state = wait_until(lambda: (lambda s: s["latched"] and s)(drone._request("status")), 45,
                               "Empty battery in flight did not latch a landing")
        finally:
            px4("failure", "battery", "ok")
        air_injected_s = round(time.monotonic() - injected, 1)
        confirm_landed_and_disarmed(observer, ground_z)
    wait_until(lambda: battery() >= LIMITS.battery_min, 90, "Battery did not recover after injection")
    data = dict(ground=ground, air=dict(reason=state["reason"], state=state["state"],
                                        injected_wall_s=air_injected_s))
    record("M04_battery", data)
    assert ground["supervisor"] == "BATTERY_LOW", data
    # PX4 may react at the same moment (its own failsafe takes it out of offboard);
    # either way the supervisor must not continue the mission.
    assert state["reason"] in ("BATTERY_LOW", "CONTROL_LOST"), data
    control()._request("reset")


# ---------------------------------------------------------------- M03 (last: restarts the service)

def test_m03_supervisor_loss_px4_lands_on_its_own(observer):
    """Kill the mission service mid-hover: PX4 alone must land (COM_OF_LOSS_T/COM_OBL_RC_ACT)."""
    ground_z = ready_at_origin(observer)
    CONTROL.mkdir(parents=True, exist_ok=True)
    pid = int((CONTROL / "pid").read_text())
    navs = []
    drone = Drone()
    drone.__enter__()
    try:
        drone.takeoff(.8)
        assert vehicle_status()["nav_state"] == NAV_OFFBOARD
        (CONTROL / "allow-stop").touch()
        killed_at = time.monotonic()
        os.kill(pid, signal.SIGKILL)
        drone.closed.set()
        for _ in range(20):
            navs.append(vehicle_status()["nav_state"])
            if navs[-1] == NAV_AUTO_LAND:
                break
            time.sleep(.25)
        confirm_landed_and_disarmed(observer, ground_z, timeout=180)
        landed_at = time.monotonic()
    finally:
        (CONTROL / "restart").touch()
    wait_ready(timeout=120)
    control()._request("reset")
    data = dict(nav_states_after_kill=navs, wall_seconds_to_landed=round(landed_at - killed_at, 1),
                px4_params=dict(COM_OF_LOSS_T=.5, COM_OBL_RC_ACT=4))
    record("M03_supervisor_loss", data)
    assert NAV_AUTO_LAND in navs, data
