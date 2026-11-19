import pytest
from zymyr.core import Supervisor, FlightError
from zymyr.testing import TestBackend
from zymyr.teacher import TeacherControl


def setup():
    clock = lambda: 10.0
    backend = TestBackend(clock=clock)
    backend.tick()
    return Supervisor(backend, clock=clock), TeacherControl("a-long-teacher-password", clock=clock)


def test_authenticated_update_is_audited():
    supervisor, teacher = setup()
    result = teacher.update(supervisor, "a-long-teacher-password", {"height": 1.0})
    assert result["height"] == supervisor.limits.height == 1.0
    assert supervisor.events[-1]["event"] == "teacher_limits"
    assert "password" not in str(supervisor.events)


def test_wrong_password_is_rate_limited():
    supervisor, teacher = setup()
    with pytest.raises(FlightError, match="Invalid teacher"):
        teacher.update(supervisor, "wrong", {"height": 1.0})
    with pytest.raises(FlightError) as error:
        teacher.update(supervisor, "a-long-teacher-password", {"height": 1.0})
    assert error.value.code == "TEACHER_RATE_LIMIT"
    assert supervisor.limits.height == 1.5


@pytest.mark.parametrize("changes", [{"height": 2}, {"speed": 1}, {"xmin": -2}, {"lease_timeout": 99}, {"height": float("nan")}, {"xmin": 1,"xmax": -1}])
def test_invalid_changes_are_atomic(changes):
    supervisor, teacher = setup()
    original = supervisor.limits
    with pytest.raises((FlightError, ValueError)):
        teacher.update(supervisor, "a-long-teacher-password", changes)
    assert supervisor.limits is original


def test_owner_blocks_reconfiguration():
    supervisor, teacher = setup()
    supervisor.acquire()
    with pytest.raises(FlightError) as error:
        teacher.update(supervisor, "a-long-teacher-password", {"height": 1.0})
    assert error.value.code == "BUSY"


def test_stale_telemetry_rejected_with_controlled_clock():
    supervisor, teacher = setup()
    supervisor.backend.t.received = 9.0
    original = supervisor.limits
    with pytest.raises(FlightError) as error:
        teacher.update(supervisor, 'a-long-teacher-password', {'height': 1.0})
    assert error.value.code == 'STALE_TELEMETRY'
    assert supervisor.limits is original
