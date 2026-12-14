"""M11: flight-readiness tools against real PX4 SITL.

The read-only preflight must pass on a healthy, landed PX4 (the camera stream is started
only on demand in SITL, so its check is reported separately) and must not take control.
The first-flight low hover stage must hold within the supervisor's 0.12 m tolerance
according to its own report and land; Gazebo confirms the landing.
"""
import os

import pytest

pytestmark = pytest.mark.sitl
if os.environ.get("ZYMYR_SITL") != "1":
    pytest.skip("Requires the Docker PX4/Gazebo stack", allow_module_level=True)

from zymyr import Drone  # noqa: E402
from zymyr.first_flight import STAGES, fly_stage  # noqa: E402
from zymyr.preflight import run as preflight  # noqa: E402
from sim.checks.test_safety import (confirm_landed_and_disarmed, observer, ready_at_origin,  # noqa: F401,E402
                                    record, status)


def test_m11_preflight_and_first_flight_stage(observer):
    ground_z = ready_at_origin(observer)
    ok, checks = preflight(host=False)
    failed = {k: d for k, p, d in checks if p is False}
    assert set(failed) <= {"video"}, failed
    names = {k for k, _, _ in checks}
    assert {"map", "ev", "height", "attitude", "channels", "battery", "landed", "latch"} <= names, names
    assert status()["state"] == "IDLE" and not status()["latched"]
    with Drone() as drone:
        stage = fly_stage(drone, "hover_low", STAGES["hover_low"])
    confirm_landed_and_disarmed(observer, ground_z)
    record("M11_readiness", dict(preflight={k: p for k, p, _ in checks}, hover_low=stage))
    assert stage["landed"] and stage["hold"]["samples"] > 20, stage
    assert stage["hold"]["within_tolerance"], stage
