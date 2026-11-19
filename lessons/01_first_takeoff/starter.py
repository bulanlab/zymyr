"""Starting point: complete the lesson using the provided SDK."""
from zymyr import Drone

if __name__ == "__main__":
    with Drone() as drone:
        # Add the mission steps here. Never exceed the configured limits.
        print(drone.get_position())
