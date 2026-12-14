"""Visit markers 1 and 2, confirm each with the camera, come back and land (lesson 05)."""
from zymyr import Drone

STOPS = {1: (0.6, 0.6), 2: (-0.6, 0.6)}


def run(drone):
    drone.takeoff(0.8)
    seen = []
    for marker_id, (x, y) in STOPS.items():
        drone.navigate(x, y, 0.8, speed=0.3)
        marker = drone.wait_for_marker(marker_id, timeout=5)
        if marker is None:
            drone.set_led("red")
            print("marker", marker_id, "not seen")
            break
        # Centre over the mapped marker position and look again.
        drone.navigate(marker.x, marker.y, 0.8, speed=0.2)
        drone.wait_for_marker(marker_id, timeout=3)
        seen.append(marker_id)
        drone.set_led("green")
    drone.navigate(0.0, 0.0, 0.8, speed=0.3)
    drone.land()
    return seen == list(STOPS)


if __name__ == "__main__":
    with Drone() as drone:
        if not run(drone):
            raise SystemExit("Not all markers seen / Не все метки найдены / Барлық маркер табылмады")
