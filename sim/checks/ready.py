"""Wait for authenticated, fresh preflight telemetry before running a command."""
import os
import sys
import time
from zymyr import Drone, FlightError

def wait_ready(timeout=90):
    drone=Drone()
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:
            status=drone._request("status")
            if status["telemetry_fresh"] and status["position_valid"] and status["battery"]>=.25:
                return
        except FlightError:pass
        time.sleep(.25)
    raise RuntimeError("SITL did not provide healthy telemetry before the deadline")

if __name__=="__main__":
    wait_ready()
    if len(sys.argv)>1:os.execvp(sys.argv[1],sys.argv[1:])
