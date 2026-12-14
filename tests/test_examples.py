"""Fast behavioural checks using a labelled test double, not flight acceptance."""
import importlib
import unittest
from zymyr.core import Supervisor, FlightError
from zymyr.client import Position, Marker
from zymyr.testing import TestBackend
from tests.test_core import Clock

class DirectDrone:
    def __init__(self):
        self.clock=Clock();self.backend=TestBackend(self.clock)
        self.supervisor=Supervisor(self.backend,clock=self.clock)
        self.session=self.supervisor.acquire();self.counter=0
    def command(self,action,**arguments):
        self.counter+=1
        command=self.supervisor.submit(self.session,action,arguments,str(self.counter))
        for _ in range(4000):
            self.clock.now+=.02
            self.supervisor.keepalive(self.session)
            self.backend.tick();self.supervisor.tick()
            result=self.supervisor.result(self.session,command["id"])
            if result["status"]=="succeeded":return
            if result["status"]=="failed":raise FlightError(result["error"],"Failed")
        raise AssertionError("Test mission did not terminate")
    def takeoff(self,z):self.command("takeoff",z=z)
    def land(self):self.command("land")
    def navigate(self,x,y,z,speed=.5,frame_id="map"):
        self.command("navigate",x=x,y=y,z=z,speed=speed,frame_id=frame_id)
    def set_led(self,color):self.backend.led(color)
    def find_marker(self,id):return Marker(**self.backend.marker(id))

class ExampleTests(unittest.TestCase):
    def test_all_examples_finish_landed(self):
        for name in ("takeoff_land","square","marker_route","find_marker","patrol"):
            with self.subTest(name=name):
                drone=DirectDrone()
                result=importlib.import_module("examples."+name).run(drone)
                self.assertFalse(drone.backend.t.armed)
                self.assertTrue(drone.backend.t.landed)
                if name=="find_marker":self.assertTrue(result)
