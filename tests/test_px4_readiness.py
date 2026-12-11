"""Ground initial alignment must allow readiness; unsafe states stay rejected."""
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace
import pytest

path = Path(__file__).resolve().parents[1]/"ros2/zymyr_bridge/zymyr_bridge/readiness.py"
spec = importlib.util.spec_from_file_location("px4_readiness", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def position(**changes):
    values = dict(xy_valid=True, z_valid=True, heading_good_for_control=False,
                  x=0., y=0., z=0., heading=0.)
    return SimpleNamespace(**(values | changes))


def test_initial_alignment_does_not_require_in_flight_mag_alignment():
    assert module.position_ready(position(), attitude_aligned=True)


@pytest.mark.parametrize("changes", [dict(xy_valid=False), dict(z_valid=False),
    dict(x=math.nan), dict(y=math.inf), dict(z=math.nan), dict(heading=math.nan)])
def test_invalid_position_is_rejected(changes):
    assert not module.position_ready(position(**changes), attitude_aligned=True)


def test_missing_alignment_and_reset_are_rejected():
    assert not module.position_ready(position(), attitude_aligned=False)
    assert not module.position_ready(position(), attitude_aligned=True, reset_detected=True)
