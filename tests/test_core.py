import math
import unittest
from zymyr.core import FlightError, Limits, Supervisor
from zymyr.testing import TestBackend


class Clock:
    def __init__(self): self.now = 100.0
    def __call__(self): return self.now


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.backend = TestBackend(self.clock)
        self.s = Supervisor(self.backend, clock=self.clock)
        self.session = self.s.acquire()

    def advance(self, seconds, heartbeat=True):
        for _ in range(round(seconds/0.02)):
            self.clock.now += 0.02
            if heartbeat: self.s.keepalive(self.session)
            self.backend.tick()
            self.s.tick()

    def fly(self):
        self.s.submit(self.session, "takeoff", dict(z=0.8), "takeoff")
        self.advance(4)
        self.assertEqual(self.s.result(self.session, self.session+":takeoff")["status"], "succeeded")

    def test_nonfinite_and_outside_rejected_before_arming(self):
        for z in [math.nan, math.inf, -1, 1.6, True]:
            with self.assertRaises(FlightError): self.s.submit(self.session,"takeoff",dict(z=z),"invalid")
            self.assertFalse(self.backend.t.armed)

    def test_lease_loss_latches_landing(self):
        self.fly()
        self.advance(3, heartbeat=False)
        self.assertTrue(self.s.latched)
        self.assertEqual(self.s.reason,"LEASE_EXPIRED")
        with self.assertRaises(FlightError): self.s.submit(self.session,"navigate",dict(x=0,y=0,z=1),"late")
        self.advance(3, heartbeat=False)
        self.assertFalse(self.backend.t.armed)

    def test_body_frame_rotates_then_validates_geofence(self):
        self.fly()
        self.backend.t.yaw = math.pi/2
        cmd=self.s.submit(self.session,"navigate",dict(x=0.5,y=0,z=0,frame_id="body"),"body")
        self.assertAlmostEqual(cmd["target"][0],0,places=5)
        self.assertAlmostEqual(cmd["target"][1],0.5)

    def test_operator_reset_on_ground_clears_estimator_latch_only_then(self):
        cleared=[]
        self.backend.clear_estimator_latch=lambda: cleared.append(True)
        self.fly()
        with self.assertRaises(FlightError):self.s.reset()   # airborne: latch stays
        self.assertEqual(cleared,[])
        self.s.submit(self.session,"land",{},"land");self.advance(8)
        self.s.reset()
        self.assertEqual(cleared,[True])

    def test_first_stop_reason_is_kept_when_session_closes(self):
        self.fly();self.s.stop()
        self.s.release(self.session)
        self.assertEqual(self.s.reason,"USER_STOP")

    def test_slow_diagnostics_never_block_the_control_lock(self):
        # SITL runs 48782146840-era: a slow ROS graph query inside status() held the
        # supervisor lock, the control tick missed 0.5 s and the backend landed the drone.
        import threading
        release=threading.Event();entered=threading.Event()
        def slow():
            entered.set();release.wait(5);return {}
        self.backend.diagnostics=slow
        worker=threading.Thread(target=self.s.status);worker.start()
        self.assertTrue(entered.wait(2))
        self.assertTrue(self.s.lock.acquire(timeout=.2),"status() held the control lock during diagnostics")
        self.s.lock.release();release.set();worker.join(2)

    def test_stop_cannot_be_cancelled_and_reset_requires_disarm(self):
        self.fly();self.s.stop()
        with self.assertRaises(FlightError):self.s.reset()
        self.advance(3)
        self.s.reset()
        self.assertEqual(self.s.state,"IDLE")

    def test_duplicate_does_not_restart(self):
        args=dict(z=0.8)
        a=self.s.submit(self.session,"takeoff",args,"id")
        b=self.s.submit(self.session,"takeoff",args,"id")
        self.assertEqual(a,b)
        self.advance(4)
        self.assertEqual(self.s.submit(self.session,"takeoff",args,"id")["status"],"succeeded")

    def test_preflight_low_battery_and_stale_position(self):
        self.backend.t.battery=0.1
        with self.assertRaises(FlightError):self.s.submit(self.session,"takeoff",dict(z=0.8),"a")
        self.backend.t.battery=1
        self.clock.now += 1
        with self.assertRaises(FlightError):self.s.submit(self.session,"takeoff",dict(z=0.8),"b")

    def test_rc_takeover_relinquishes_without_overwriting_mode(self):
        self.fly();self.backend.t.offboard=False;self.s.tick()
        self.assertEqual(self.s.state,"TAKEN_OVER")
        self.assertFalse(self.backend.landing)

    def test_speed_limit(self):
        self.fly()
        with self.assertRaises(FlightError):self.s.submit(self.session,"navigate",dict(x=0,y=0,z=1,speed=0.51),"fast")

    def test_command_timeout_lands(self):
        self.s.limits=Limits(command_timeout=0.5)
        self.s.submit(self.session,"takeoff",dict(z=1),"a");self.advance(1)
        self.assertEqual(self.s.reason,"TIMEOUT")

    def test_single_owner(self):
        with self.assertRaises(FlightError):self.s.acquire()
        with self.assertRaises(FlightError):self.s.keepalive("other")

if __name__ == "__main__":unittest.main()

class AdditionalSafetyTests(unittest.TestCase):
    setUp = SafetyTests.setUp
    advance = SafetyTests.advance
    fly = SafetyTests.fly
    def test_navigation_endpoint_rejected_in_rotated_body_frame(self):
        self.fly();self.backend.t.yaw=math.pi/2
        with self.assertRaises(FlightError) as exc:
            self.s.submit(self.session,"navigate",dict(x=2,y=0,z=0,frame_id="body"),"outside")
        self.assertEqual(exc.exception.code,"GEOFENCE")
        self.assertIsNone(self.s.command)

    def test_stale_telemetry_in_flight_triggers_stop(self):
        self.fly();self.clock.now+=1;self.s.tick()
        self.assertEqual(self.s.reason,"STALE_TELEMETRY")

    def test_observed_breach_latches_without_new_commands(self):
        self.fly();self.backend.t.xyz=(2,0,.8);self.s.tick()
        self.assertEqual(self.s.reason,"GEOFENCE_BREACH")

    def test_releasing_active_session_lands(self):
        self.fly();self.s.release(self.session)
        self.assertTrue(self.s.latched)
        self.assertIsNone(self.s.session)
