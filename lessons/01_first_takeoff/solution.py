"""Reference mission; run from the repository root."""
from zymyr import Drone
from examples.takeoff_land import run

if __name__ == "__main__":
    with Drone() as drone:
        run(drone)
