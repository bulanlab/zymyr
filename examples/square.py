"""Fly a square in the fixed map frame, then return and land."""
from zymyr import Drone

def run(drone):
    drone.takeoff(0.8)
    # Coordinates use metres: x east, y north, z up.
    for x,y in [(0.6,0),(0.6,0.6),(0,0.6),(0,0)]:
        drone.navigate(x,y,0.8,speed=0.3)
    drone.land()

if __name__ == "__main__":
    with Drone() as drone: run(drone)
