"""Real SITL acceptance; never substitute the kinematic backend here."""
import importlib
import json
import math
import os
from pathlib import Path
import threading
import time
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
    node.create_subscription(String,"/zymyr/vision",lambda m:visions.append(json.loads(m.data)),10)
    node.create_subscription(EstimatorStatusFlags,topic("out","estimator_status_flags",EstimatorStatusFlags),
                             lambda m:gps.append(bool(m.cs_gnss_pos or m.cs_gnss_vel)),qos_profile_sensor_data)
    executor=rclpy.executors.SingleThreadedExecutor();executor.add_node(node)
    worker=threading.Thread(target=executor.spin,daemon=True);worker.start()
    yield samples,visions,gps
    executor.shutdown();worker.join(timeout=3);node.destroy_node();rclpy.shutdown()


@pytest.mark.parametrize("name",["takeoff_land","square","marker_route","find_marker"])
def test_mission(name,monitor):
    wait_ready()
    control=Drone();control._request("reset")
    samples,visions,gps=monitor
    before=len(samples);vision_before=len(visions)
    with Drone() as drone:
        result=importlib.import_module("examples."+name).run(drone)
        state=drone._request("status")
        assert state["landed"] and not state["armed"]
        if name=="find_marker":assert result is True
    flight=samples[before:]
    Path("/opt/zymyr/logs").mkdir(parents=True,exist_ok=True)
    Path("/opt/zymyr/logs/"+name+"-truth.json").write_text(json.dumps(flight))
    assert len(flight)>20,"Independent Gazebo ground-truth observer received too few samples"
    assert max(p[3] for p in flight)>.5,"Aircraft did not actually take off"
    assert max(p[3] for p in flight)<1.65
    assert all(abs(p[1])<1.7 and abs(p[2])<1.7 for p in flight)
    assert gps and not any(gps),"GNSS was fused or estimator flags are missing"
    if name in ("marker_route","find_marker"):
        assert len(visions)>vision_before,"No camera-derived map pose received"
    if name=="square":
        remaining=flight
        for x,y in [(0.6,0),(0.6,0.6),(0,0.6),(0,0)]:
            indices=[i for i,p in enumerate(remaining) if math.hypot(p[1]-x,p[2]-y)<.2 and p[3]>.5]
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
        deadline=time.monotonic()+20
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
