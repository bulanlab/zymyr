"""Wait for healthy telemetry; preserve the reason for every startup failure."""
import json
import os
import sys
import time
from zymyr import Drone, FlightError


def wait_ready(timeout=90, *, drone=None, clock=time.monotonic, sleep=time.sleep,
               report=print):
    drone = drone if drone is not None else Drone()
    deadline = clock()+timeout
    next_report = 0
    last = {"error": "No response yet"}
    stable_since = None
    previous_resets = None
    while clock() < deadline:
        try:
            status = drone._request("status")
            last = status
            diagnostics = status.get("diagnostics", {})
            resets = diagnostics.get("reset_counters")
            healthy = (status["telemetry_fresh"] and status["position_valid"]
                       and status["battery"] >= .25
                       and diagnostics.get("external_position_fused") is True
                       and diagnostics.get("external_height_fused") is True
                       and diagnostics.get("map_observation_fresh") is True
                       and resets is not None)
            # Acquire the map frame while disarmed, not halfway through takeoff.
            # A reset or lost observation restarts the stability interval.
            if not healthy or resets != previous_resets:
                stable_since = None
            previous_resets = resets
            if healthy:
                if stable_since is None:
                    stable_since = clock()
                if clock() - stable_since >= 2:
                    report("SITL ready: "+json.dumps(status, allow_nan=False), flush=True)
                    return
        except FlightError as exc:
            stable_since = None
            last = {"error": str(exc), "code": exc.code}
        if clock() >= next_report:
            report("SITL waiting: "+json.dumps(last, allow_nan=False), flush=True)
            next_report = clock()+5
        sleep(.25)
    raise RuntimeError("SITL did not provide healthy telemetry before the deadline: "
                       +json.dumps(last, allow_nan=False))


if __name__ == "__main__":
    wait_ready()
    if len(sys.argv) > 1:
        os.execvp(sys.argv[1], sys.argv[1:])
