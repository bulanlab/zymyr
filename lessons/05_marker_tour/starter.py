"""Lesson 05: marker tour. Visit markers 1 and 2, confirm each with the camera."""
from zymyr import Drone

STOPS = {1: (0.6, 0.6), 2: (-0.6, 0.6)}

with Drone() as drone:
    drone.takeoff(z=0.8)
    for marker_id, (x, y) in STOPS.items():
        drone.navigate(x, y, 0.8, speed=0.3)
        marker = drone.wait_for_marker(marker_id, timeout=5)
        # TODO: if marker is None, turn the light red and stop the tour (break)
        # TODO: otherwise fly to marker.x, marker.y and turn the light green
    drone.navigate(0.0, 0.0, 0.8, speed=0.3)
    drone.land()
