"""The readiness diagnostic must never turn unhealthy telemetry into a pass."""
import pytest
from sim.checks.ready import wait_ready
from zymyr import FlightError


class Clock:
    def __init__(self): self.now = 0
    def __call__(self): return self.now
    def sleep(self, delay): self.now += delay


class Drone:
    def __init__(self, result): self.result = result
    def _request(self, method):
        assert method == "status"
        if isinstance(self.result, Exception): raise self.result
        return self.result


@pytest.mark.parametrize("field,value", [("telemetry_fresh", False),
    ("position_valid", False), ("battery", .24)])
def test_unhealthy_status_is_reported_and_rejected(field, value):
    clock = Clock()
    status = dict(telemetry_fresh=True, position_valid=True, battery=.9)
    status[field] = value
    reports = []
    with pytest.raises(RuntimeError, match=field):
        wait_ready(1, drone=Drone(status), clock=clock, sleep=clock.sleep,
                   report=lambda message, **kw: reports.append(message))
    assert reports and field in reports[0]


def test_connection_failure_keeps_error_code():
    clock = Clock()
    with pytest.raises(RuntimeError, match="CONNECTION"):
        wait_ready(1, drone=Drone(FlightError("CONNECTION", "unreachable")),
                   clock=clock, sleep=clock.sleep, report=lambda *a, **kw: None)


def healthy_status():
    return dict(telemetry_fresh=True, position_valid=True, battery=.9,
                diagnostics=dict(external_position_fused=True, external_height_fused=True,
                                 map_observation_fresh=True, reset_counters=[2, 1, 1]))


def test_healthy_map_must_stabilize_before_ready():
    clock = Clock()
    wait_ready(3, drone=Drone(healthy_status()),
               clock=clock, sleep=clock.sleep, report=lambda *a, **kw: None)
    assert clock.now == 2


@pytest.mark.parametrize("field", ["external_position_fused", "external_height_fused", "map_observation_fresh", "reset_counters"])
def test_missing_map_readiness_is_rejected(field):
    clock = Clock()
    status = healthy_status()
    del status["diagnostics"][field]
    with pytest.raises(RuntimeError):
        wait_ready(3, drone=Drone(status), clock=clock, sleep=clock.sleep,
                   report=lambda *a, **kw: None)


@pytest.mark.parametrize("interruption", ["reset", "vision", "connection"])
def test_unstable_map_restarts_wait(interruption):
    clock = Clock()
    class ChangingDrone:
        def _request(self, method):
            state = healthy_status()
            if clock.now >= 1 and interruption == "reset":
                state["diagnostics"]["reset_counters"] = [3, 1, 1]
            if clock.now == 1:
                if interruption == "vision":
                    state["diagnostics"]["map_observation_fresh"] = False
                if interruption == "connection":
                    raise FlightError("CONNECTION", "temporary loss")
            return state
    wait_ready(4, drone=ChangingDrone(), clock=clock, sleep=clock.sleep,
               report=lambda *a, **kw: None)
    assert clock.now == (3 if interruption == "reset" else 3.25)
