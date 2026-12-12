"""Pro example for a Jupyter notebook: log telemetry while flying and plot it.

Run cell by cell; `with Drone()` keeps the session alive while the cell runs.
"""
import time
from zymyr import Drone

log = []
with Drone() as drone:
    drone.takeoff(z=0.8)
    for dx in (0.3, 0.3, -0.3, -0.3):
        drone.navigate_relative(dx=dx, speed=0.3)
        t = drone.get_telemetry()
        log.append((time.time(), t.x, t.y, t.z, t.battery))
    drone.land()

# In a notebook:  import matplotlib.pyplot as plt; plt.plot([r[1] for r in log]); plt.show()
for row in log:
    print("t=%.1f x=%.2f y=%.2f z=%.2f battery=%.0f%%" % (row[0] - log[0][0], row[1], row[2], row[3], row[4] * 100))
