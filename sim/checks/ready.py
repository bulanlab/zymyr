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
    while clock() < deadline:
        try:
            status = drone._request("status")
            last = status
            if status["telemetry_fresh"] and status["position_valid"] and status["battery"] >= .25:
                report("SITL ready: "+json.dumps(status, allow_nan=False), flush=True)
                return
        except FlightError as exc:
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
