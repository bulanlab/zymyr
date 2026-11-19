"""Take off, reach a safe height, and land. Change height within teacher limits."""
from zymyr import Drone

def run(drone):
    # Commands wait for measured arrival, so no arbitrary sleep is needed.
    drone.set_led("blue")
    drone.takeoff(0.8)
    drone.land()
    drone.set_led("green")

if __name__ == "__main__":
    with Drone() as drone: run(drone)
