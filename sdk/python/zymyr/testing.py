"""Explicit kinematic test double. This is NOT PX4, Gazebo or a flight simulator."""
import math
import time
from .core import Telemetry, FlightError


class TestBackend:
    __test__ = False
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.t = Telemetry(received=clock(), valid=True, battery=0.9)
        self.target = self.t.xyz
        self.landing = False
        self.last = clock()
        self.color = "off"

    def telemetry(self):
        return self.t

    def begin(self, xyz, yaw):
        self.t.armed = self.t.offboard = True
        self.landing = False

    def setpoint(self, xyz, yaw):
        self.target = xyz
        self.t.yaw = yaw

    def land(self):
        self.landing = True
        self.t.offboard = False

    def relinquish(self):
        self.t.offboard = False

    def tick(self):
        now = self.clock()
        dt = max(0, min(now-self.last, 0.1))
        self.last = now
        if self.landing:
            self.target = (self.t.xyz[0], self.t.xyz[1], 0)
        delta = tuple(b-a for a,b in zip(self.t.xyz, self.target))
        dist = math.sqrt(sum(x*x for x in delta))
        factor = min(1, dt*0.5/dist) if dist else 1
        self.t.xyz = tuple(a+factor*b for a,b in zip(self.t.xyz, delta))
        self.t.landed = self.t.xyz[2] < 0.02
        if self.landing and self.t.landed:
            self.t.armed = False
        self.t.received = now

    def marker(self, marker_id):
        # Fixtures are deliberately labelled; perception tests use real images instead.
        points = {0:(0,0,0), 1:(0.6,0.6,0), 2:(-0.6,0.6,0), 3:(-0.6,-0.6,0)}
        point = points.get(marker_id)
        if not point or math.dist(self.t.xyz[:2],point[:2]) > 0.7 or self.t.xyz[2] < 0.3:
            raise FlightError("MARKER_NOT_FOUND", "Test fixture is outside the visible area")
        return dict(id=marker_id, x=point[0], y=point[1], z=0, age=0, frame_id="map", source="test_fixture")

    def led(self, color):
        self.color = color
