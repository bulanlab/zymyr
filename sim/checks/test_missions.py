"""Real SITL acceptance; never substitute the kinematic backend here."""
import importlib
import json
import math
import os
from pathlib import Path
import threading
import time
import uuid
import pytest

pytestmark=pytest.mark.sitl
if os.environ.get("ZYMYR_SITL")!="1":
    pytest.skip("Requires the Docker PX4/Gazebo stack",allow_module_level=True)

import rclpy
from tf2_msgs.msg import TFMessage
from std_msgs.msg import String
from px4_msgs.msg import EstimatorStatusFlags
from rclpy.qos import qos_profile_sensor_data
from zymyr import Drone
from zymyr_bridge.backend import topic
from sim.checks.ready import wait_ready
from sim.checks.evidence import body_heights, validate_truth, validate_gnss
from zymyr.core import Limits

TAKEOFF_Z = .8
# Written at image build from the vehicle model files (tools/sitl_hover_thrust.py).
GEOMETRY = Path("/opt/zymyr/build-manifest/sitl-hover-thrust.json")


def body_offset():
    return float(json.loads(GEOMETRY.read_text())["body_above_model_origin_m"])


@pytest.fixture(scope="module")
def monitor():
    rclpy.init()
    node=rclpy.create_node("zymyr_acceptance_observer")
    samples=[];visions=[];gps=[]
    def pose(msg):
        for t in msg.transforms:
            name=t.child_frame_id
            if "x500_flow" in name and "::" not in name:
                p=t.transform.translation
                samples.append((time.monotonic(),p.x,p.y,p.z))
    node.create_subscription(TFMessage,"/zymyr/truth",pose,qos_profile_sensor_data)
    node.create_subscription(String,"/zymyr/vision",lambda m:visions.append((time.monotonic(),json.loads(m.data))),10)
    node.create_subscription(EstimatorStatusFlags,topic("out","estimator_status_flags",EstimatorStatusFlags),
                             lambda m:gps.append((time.monotonic(),bool(m.cs_gnss_pos or m.cs_gnss_vel))),qos_profile_sensor_data)
    executor=rclpy.executors.SingleThreadedExecutor();executor.add_node(node)
    worker=threading.Thread(target=executor.spin,daemon=True);worker.start()
    yield samples,visions,gps
    executor.shutdown();worker.join(timeout=3);node.destroy_node();rclpy.shutdown()


def wait_for_steady_observer(samples, span=1.5, max_gap=.25, timeout=15):
    """Start a flight only once the independent pose stream is continuous.

    Run 48738485366: the first mission began right after the observer subscribed and the
    first pose inside the flight window arrived 0.59 s after the command, failing the
    0.5 s coverage check although the flight succeeded. The check itself is unchanged.
    """
    deadline = time.monotonic()+timeout
    while True:
        now = time.monotonic()
        recent = [row[0] for row in list(samples) if row[0] >= now-span]
        if recent and recent[0]-(now-span) <= max_gap and now-recent[-1] <= max_gap \
                and all(b-a <= max_gap for a, b in zip(recent, recent[1:])):
            return
        if now >= deadline:
            pytest.fail("Independent pose stream is not continuous before mission preparation")
        time.sleep(.05)


def prepare_origin(monitor):
    """Return by the normal safety-controlled API, never teleport the model."""
    wait_ready()
    control = Drone()
    control._request("reset")
    samples = monitor[0]
    wait_for_steady_observer(samples)
    if math.hypot(samples[-1][1], samples[-1][2]) > .1:
        with Drone() as drone:
            drone.takeoff(.8)
            drone.navigate(0, 0, .8, speed=.3)
            drone.land()
        control._request("reset")
        deadline = time.monotonic()+5
        while time.monotonic() < deadline:
            if (time.monotonic()-samples[-1][0] <= .5
                    and math.hypot(samples[-1][1], samples[-1][2]) <= .12):
                break
            time.sleep(.05)
        else:
            pytest.fail("Independent observer did not confirm return to origin")
    wait_for_steady_observer(samples)


def print_attempt_summary(attempt):
    """Compact failure evidence for CI logs: what the rubric saw, every ~0.5 s."""
    evidence=attempt.get("evidence") or {}
    samples=evidence.get("samples") or []
    print("ATTEMPT samples=%d markers=%d issues=%s" % (len(samples), len(evidence.get("markers") or []),
                                                     evidence.get("issues")))
    last=None
    for s in samples:
        if last is None or s["t"]-last>=.5 or s is samples[-1]:
            last=s["t"]
            print("ATTEMPT t=%.2f xyz=%s landed=%s armed=%s valid=%s" % (
                s["t"], [None if v is None else round(v,3) for v in s["xyz"]], s["landed"], s["armed"], s["valid"]))


@pytest.mark.parametrize("name",["takeoff_land","square","marker_route","find_marker"])
def test_mission(name,monitor,lesson=None):
    prepare_origin(monitor)
    samples,visions,gps=monitor
    deadline=time.monotonic()+5
    while not samples or time.monotonic()-samples[-1][0]>.5:
        if time.monotonic()>=deadline:
            pytest.fail("No fresh independent ground pose before takeoff")
        time.sleep(.05)
    ground_z=samples[-1][3]
    started=time.monotonic()
    evidence_dir=Path("/opt/zymyr/logs/missions")/(name+"-"+uuid.uuid4().hex[:8])
    evidence_dir.mkdir(parents=True)
    try:
        with Drone() as drone:
            result=importlib.import_module("examples."+name).run(drone)
            state=drone._request("status")
            assert state["telemetry_fresh"] and state["landed"] and not state["armed"]
            if name=="find_marker":assert result is True
            if lesson is not None:
                # Read before releasing the session so feedback belongs to this attempt.
                report=drone.lesson_report(lesson, language="en")
                (evidence_dir/"lesson-report.json").write_text(json.dumps(report))
                if report["status"]!="passed":
                    print("LESSON REPORT", json.dumps(report))
                    attempt=drone._request("attempt_report", lesson=lesson, language="en")
                    (evidence_dir/"attempt.json").write_text(json.dumps(attempt, default=str))
                    print_attempt_summary(attempt)
                assert report["status"]=="passed", report
    finally:
        ended=time.monotonic()
        flight=[p for p in samples if started<=p[0]<=ended]
        flight_vision=[p for p in visions if started<=p[0]<=ended]
        flight_gps=[p for p in gps if started<=p[0]<=ended]
        # Keep observations even when the mission raises; never reuse another run's evidence.
        for label,data in (("truth",flight),("vision",flight_vision),("gnss",flight_gps)):
            (evidence_dir/(label+".json")).write_text(json.dumps(data))
        (evidence_dir/"window.json").write_text(json.dumps(dict(started=started,ended=ended,ground_z=ground_z)))
    offset=body_offset()
    tolerance=Limits().tolerance
    validate_truth(flight,started,ended,ground_z,body_offset=offset,target_z=TAKEOFF_Z,tolerance=tolerance)
    validate_gnss(flight_gps,started,ended)
    if name in ("marker_route","find_marker"):
        assert flight_vision,"No camera-derived map pose received during this mission"
    if name=="square":
        remaining=flight
        for x,y in [(0.6,0),(0.6,0.6),(0,0.6),(0,0)]:
            heights=body_heights(remaining,offset)
            indices=[i for i,p in enumerate(remaining)
                     if math.hypot(p[1]-x,p[2]-y)<.2 and heights[i]>=TAKEOFF_Z-tolerance]
            assert indices,"Square corner was not reached in order"
            remaining=remaining[indices[0]+1:]
    if name=="find_marker":
        assert math.hypot(flight[-1][1]-.6,flight[-1][2]-.6)<.2


def test_client_loss_requests_landing(monitor):
    wait_ready()
    control=Drone();control._request("reset")
    with Drone() as drone:
        drone.takeoff(.8)
        # Stop application heartbeats without stopping PX4 or the supervisor.
        drone.closed.set()
        # Supervisor reaction is wall-clock: 2 s lease plus margin, never relaxed.
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            status=control._request("status")
            if status["latched"]:break
            time.sleep(.1)
        else:pytest.fail("Client loss did not latch a landing request")
        assert status["reason"]=="LEASE_EXPIRED"
        # Physical descent runs in simulated time; CPU-only CI runs at ~0.2-0.3x real time.
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            status=control._request("status")
            if status["landed"] and not status["armed"]:break
            time.sleep(.1)
        else:pytest.fail("Client loss did not result in landing")
        assert status["reason"]=="LEASE_EXPIRED"
        assert status["latched"]


def test_outside_target_is_rejected(monitor):
    from zymyr import FlightError
    wait_ready()
    control=Drone();control._request("reset")
    with Drone() as drone:
        drone.takeoff(.8)
        with pytest.raises(FlightError) as exc:drone.navigate(10,0,.8)
        assert exc.value.code=="GEOFENCE"
        drone.land()


def test_missing_marker_ends_with_landing(monitor):
    from examples.find_marker import run
    wait_ready()
    control=Drone();control._request("reset")
    with Drone() as drone:
        assert run(drone,target_id=49) is False
        state=drone._request("status")
        assert state["landed"] and not state["armed"]
