"""Visit known map locations and confirm the expected visible marker."""
from zymyr import Drone, FlightError
import time

def observe(drone,marker_id,timeout=3):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        try:return drone.find_marker(marker_id)
        except FlightError as exc:
            if exc.code!="MARKER_NOT_FOUND":raise
        time.sleep(0.1)
    raise FlightError("MARKER_NOT_FOUND","Expected marker was not observed")

def run(drone):
    drone.takeoff(0.8)
    # The route uses map coordinates, but confirmation must come from the camera.
    for marker_id,x,y in [(1,0.6,0.6),(2,-0.6,0.6),(3,-0.6,-0.6)]:
        drone.navigate(x,y,0.8,speed=0.3)
        observe(drone,marker_id)
        drone.set_led("green")
    drone.navigate(0,0,0.8,speed=0.3)
    drone.land()

if __name__ == "__main__":
    with Drone() as drone: run(drone)
