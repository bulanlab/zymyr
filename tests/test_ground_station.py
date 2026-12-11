"""A faulted test ground station must stop advertising a healthy connection."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import pytest

spec = importlib.util.spec_from_file_location("ground_station", Path(__file__).resolve().parents[1] / "sim/container/ground_station.py")
gcs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gcs)
MAV = SimpleNamespace(MAV_AUTOPILOT_PX4=12, MAV_TYPE_GCS=6,
                      MAV_AUTOPILOT_INVALID=8, MAV_STATE_ACTIVE=4)


def message(system=1, component=1, autopilot=12, kind="HEARTBEAT"):
    return SimpleNamespace(get_srcSystem=lambda: system, get_srcComponent=lambda: component,
        get_type=lambda: kind, autopilot=autopilot, base_mode=0, system_status=3)


class Link:
    def __init__(self, incoming):
        self.now = 0
        self.incoming = incoming
        self.sent = []
        self.mav = SimpleNamespace(heartbeat_send=lambda *args: self.sent.append((self.now, args)))
    def recv_match(self, **kwargs):
        self.now += .25
        return self.incoming(self.now)


def healthy():
    return {"state": "IDLE", "diagnostics": {"executor_alive": True}}


def invoke(link, status=healthy):
    gcs.run(link, status, MAV, clock=lambda: link.now,
            report=lambda *a, **k: None, startup_timeout=1)


@pytest.mark.parametrize("msg", [None, message(system=2), message(component=2),
                                  message(autopilot=8), message(kind="ATTITUDE")])
def test_only_identified_px4_can_establish_link(msg):
    link = Link(lambda now: msg)
    with pytest.raises(RuntimeError, match="no PX4 heartbeat"):
        invoke(link)
    assert link.sent == []


def test_receive_loss_stops_ground_heartbeat():
    link = Link(lambda now: message() if now == .25 else None)
    with pytest.raises(RuntimeError, match="receive link stopped"):
        invoke(link)
    assert link.sent and all(t <= 2.25 for t, _ in link.sent)
    assert link.sent[0][1] == (6, 8, 0, 0, 4)


def test_other_packets_do_not_replace_px4_heartbeat():
    link = Link(lambda now: message() if now == .25 else message(kind="ATTITUDE"))
    with pytest.raises(RuntimeError, match="receive link stopped"):
        invoke(link)
    assert link.now <= 15.75


@pytest.mark.parametrize("failure", [OSError("service lost"), {"state": "IDLE", "diagnostics": {"executor_alive": False}}])
def test_service_fault_stops_advertising(failure):
    link = Link(lambda now: message())
    def status():
        if link.sent:
            if isinstance(failure, Exception):
                raise failure
            return failure
        return healthy()
    with pytest.raises(RuntimeError, match="mission service unavailable"):
        invoke(link, status)
    assert len(link.sent) == 1


def test_startup_service_failure_never_advertises():
    link = Link(lambda now: message())
    with pytest.raises(RuntimeError, match="mission service unavailable"):
        invoke(link, lambda: {})
    assert not link.sent


def test_delayed_health_response_cannot_announce_stale_link():
    link = Link(lambda now: message())
    def status():
        link.now += 3
        return healthy()
    with pytest.raises(RuntimeError, match="receive link stopped"):
        invoke(link, status)
    assert not link.sent


def test_hardware_invocation_is_refused(monkeypatch):
    monkeypatch.delenv("ZYMYR_SITL", raising=False)
    with pytest.raises(RuntimeError, match="restricted to SITL"):
        gcs.main()
