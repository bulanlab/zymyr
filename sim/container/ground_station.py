"""Headless SITL ground monitor, not a hardware operator station.

Receive genuine PX4 MAVLink status and log health/arming messages. Advertise
this GCS only while both the receive loop and mission service are responsive.
No arming, setpoint, parameter, or flight commands are sent over this link.
"""
import json
import os
import time
import urllib.request


def service_status():
    request = urllib.request.Request(
        "http://127.0.0.1:8080/api", data=b'{"action":"status"}',
        headers={"Authorization": "Bearer " + os.environ["ZYMYR_TOKEN"],
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=.5) as response:
        return json.load(response)


def run(link, status, mav, *, clock=time.monotonic, report=print,
        startup_timeout=90):
    started = clock()
    next_heartbeat = started
    last_rx = last_heartbeat = None
    announced = False
    vehicle = {}
    while True:
        message = link.recv_match(blocking=True, timeout=.05)
        now = clock()
        if (message is not None and message.get_srcSystem() == 1
                and message.get_srcComponent() == 1):
            kind = message.get_type()
            if kind == "HEARTBEAT" and message.autopilot == mav.MAV_AUTOPILOT_PX4:
                last_heartbeat = now
                vehicle = dict(base_mode=message.base_mode,
                               system_status=message.system_status)
            if last_heartbeat is not None:
                last_rx = now
                if kind == "STATUSTEXT":
                    report(json.dumps(dict(event="px4_status", time=now, severity=message.severity,
                                           text=message.text)), flush=True)
        if last_heartbeat is None:
            if now - started > startup_timeout:
                raise RuntimeError("Ground station: no PX4 heartbeat before startup deadline")
            continue
        # Heartbeats follow simulation time; other MAVLink streams are faster.
        # These are monitor-link watchdogs, not changes to vehicle safety limits.
        if now - last_rx > 2 or now - last_heartbeat > 15:
            raise RuntimeError("Ground station: PX4 receive link stopped")
        if now < next_heartbeat:
            continue
        try:
            state = status()
            if (not isinstance(state.get("state"), str)
                    or state.get("diagnostics", {}).get("executor_alive") is not True):
                raise RuntimeError("Mission service or PX4 executor is unhealthy")
        except Exception as exc:
            if announced or clock() - started > startup_timeout:
                raise RuntimeError("Ground station: mission service unavailable") from exc
            next_heartbeat = clock() + .25
            continue
        if clock() - last_rx > 2 or clock() - last_heartbeat > 15:
            raise RuntimeError("Ground station: PX4 receive link stopped")
        # Same loop as receive/health checks: a wedged monitor cannot keep sending.
        link.mav.heartbeat_send(mav.MAV_TYPE_GCS, mav.MAV_AUTOPILOT_INVALID,
                                0, 0, mav.MAV_STATE_ACTIVE)
        announced = True
        next_heartbeat = clock() + 1
        report(json.dumps(dict(event="gcs_heartbeat", time=clock(), vehicle=vehicle,
                               mission_state=state["state"],
                               telemetry_fresh=state.get("telemetry_fresh"),
                               reason=state.get("reason"),
                               diagnostics=state.get("diagnostics"))), flush=True)


def main():
    if os.environ.get("ZYMYR_SITL") != "1":
        raise RuntimeError("This ground monitor is restricted to SITL")
    from pymavlink import mavutil
    link = mavutil.mavlink_connection("udpin:127.0.0.1:14550", source_system=255,
                                     source_component=190, dialect="common")
    try:
        run(link, service_status, mavutil.mavlink)
    finally:
        link.close()


if __name__ == "__main__":
    main()
