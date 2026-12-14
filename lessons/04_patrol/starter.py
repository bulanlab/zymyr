"""Lesson 04: patrol. Fly the square twice using a loop instead of copying commands."""
from zymyr import Drone

CORNERS = [(0.6, 0.0), (0.6, -0.6), (0.0, -0.6), (0.0, 0.0)]

with Drone() as drone:
    drone.takeoff(z=0.8)
    for lap in range(2):
        # TODO: visit every corner in CORNERS with drone.navigate(x, y, 0.8, speed=0.3)
        print("lap", lap + 1)
    drone.land()
