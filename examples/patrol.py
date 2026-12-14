"""Two laps of a patrol square written with a loop (lesson 04)."""
from zymyr import Drone

CORNERS = [(0.6, 0.0), (0.6, -0.6), (0.0, -0.6), (0.0, 0.0)]


def run(drone, laps=2):
    drone.takeoff(0.8)
    for lap in range(laps):
        for x, y in CORNERS:
            drone.navigate(x, y, 0.8, speed=0.3)
        print("lap", lap + 1, "done")
    drone.land()
    return True


if __name__ == "__main__":
    with Drone() as drone:
        run(drone)
