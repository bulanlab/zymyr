"""Search a bounded area for a marker and land at its mapped position."""
from zymyr import Drone, FlightError
from examples.marker_route import observe

def run(drone,target_id=1):
    drone.takeoff(0.8)
    # Search order is independent of the target ID; never search indefinitely.
    for x,y in [(0,0),(0.6,0),(0.6,0.6),(-0.6,0.6),(-0.6,-0.6),(0.6,-0.6)]:
        drone.navigate(x,y,0.8,speed=0.3)
        try: marker=observe(drone,target_id,timeout=1)
        except FlightError as exc:
            if exc.code=="MARKER_NOT_FOUND":continue
            raise
        drone.navigate(marker.x,marker.y,0.8,speed=0.2)
        # Re-observe at the target before requesting landing.
        observe(drone,target_id)
        drone.set_led("green")
        drone.land()
        return True
    drone.set_led("red")
    drone.land()
    return False

if __name__ == "__main__":
    with Drone() as drone:
        if not run(drone):raise SystemExit("Marker not found / Метка не найдена / Маркер табылмады")
