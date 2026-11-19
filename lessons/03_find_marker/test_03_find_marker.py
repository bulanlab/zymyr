"""Exercise the reference lesson in actual PX4/Gazebo."""
import pytest
from sim.checks.test_missions import monitor, test_mission as _verify
pytestmark = pytest.mark.sitl

def test_reference_lesson(monitor):
    _verify("find_marker", monitor, lesson="03_find_marker")
