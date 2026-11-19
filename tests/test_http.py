import threading
import time
import unittest
from zymyr import Drone, FlightError
from zymyr.core import Supervisor
from zymyr.server import make_server
from zymyr.testing import TestBackend

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.backend=TestBackend();self.s=Supervisor(self.backend)
        self.token="test-only-credential-not-for-deployment"
        self.server=make_server(self.s,self.token,0)
        self.endpoint="http://127.0.0.1:"+str(self.server.server_port)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.stop=threading.Event()
        def update():
            while not self.stop.wait(.02):self.backend.tick();self.s.tick()
        self.worker=threading.Thread(target=update,daemon=True);self.worker.start()
    def tearDown(self):
        self.stop.set();self.worker.join();self.server.shutdown();self.server.server_close();self.thread.join()
    def test_invalid_token(self):
        with self.assertRaises(FlightError):Drone(self.endpoint,"bad").get_position()
    def test_context_lands_after_program_finishes(self):
        with Drone(self.endpoint,self.token) as drone:
            drone.takeoff(.4)
            self.assertGreater(drone.get_position().z,.25)
        self.assertFalse(self.backend.t.armed)
        self.assertEqual(self.s.state,"LANDED")
    def test_example_first_flight(self):
        from examples.takeoff_land import run
        with Drone(self.endpoint,self.token) as drone:run(drone)
        self.assertFalse(self.backend.t.armed)
        self.assertEqual(self.backend.color,"green")
    def test_dashboard_has_no_embedded_credential(self):
        from urllib.request import urlopen
        with urlopen(self.endpoint + "/") as response:
            page = response.read().decode()
            self.assertIn("BULAN ZYMYR", page)
            self.assertNotIn(self.token, page)
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])

    def test_teacher_api_disabled_by_default(self):
        with self.assertRaises(FlightError) as error:
            Drone(self.endpoint, self.token)._request("teacher_limits", password="anything", limits={"height": 1})
        self.assertEqual(error.exception.code, "TEACHER_DISABLED")
    def test_teacher_api_requires_separate_password(self):
        from zymyr.teacher import TeacherControl
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        teacher = TeacherControl("separate-teacher-password")
        self.server = make_server(self.s, self.token, 0, teacher)
        self.endpoint = "http://127.0.0.1:" + str(self.server.server_port)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        result = Drone(self.endpoint, self.token)._request(
            "teacher_limits", password="separate-teacher-password", limits={"height": 1.0})
        self.assertEqual(result["height"], 1.0)
        self.assertEqual(self.s.limits.height, 1.0)
    def test_editor_compile_uses_current_limits(self):
        from zymyr.core import Limits
        drone=Drone(self.endpoint,self.token)
        result=drone._request('compile_mission',steps=[{'action':'takeoff','z':.4},{'action':'land'}])
        self.assertIn('drone.takeoff(z=0.4)',result['python'])
        self.s.limits=Limits(height=.3)
        with self.assertRaises(FlightError) as error:
            drone._request('compile_mission',steps=[{'action':'takeoff','z':.4},{'action':'land'}])
        self.assertEqual(error.exception.code,'HEIGHT')

    def test_static_asset_allowlist_blocks_traversal(self):
        from urllib.request import urlopen
        from urllib.error import HTTPError
        with self.assertRaises(HTTPError) as error:
            urlopen(self.endpoint+'/vendor/blockly/../../server.py')
        self.assertEqual(error.exception.code,404)

    def test_server_owned_lesson_report(self):
        with Drone(self.endpoint,self.token) as drone:
            drone.takeoff(.8)
            drone.land()
            report=drone._request('lesson_report',lesson='01_first_takeoff',language='ru',evidence={'complete':False})
            self.assertEqual(report['status'],'passed')
            report=drone._request('lesson_report',lesson='02_square',language='en')
            self.assertEqual(report['status'],'incomplete')
        with self.assertRaises(FlightError):
            Drone(self.endpoint,self.token)._request('lesson_report',lesson='01_first_takeoff')

    def test_stop_never_passes_lesson(self):
        with Drone(self.endpoint,self.token) as drone:
            drone.takeoff(.8)
            drone.land()
            drone.emergency_stop()
            report=drone._request('lesson_report',lesson='01_first_takeoff')
            self.assertEqual(report['status'],'unassessable')
            export=drone._request('attempt_report',lesson='01_first_takeoff')
            self.assertEqual(export['assessment']['status'],'unassessable')
            self.assertTrue(export['evidence']['broken'])

    def test_square_lesson_from_backend_samples(self):
        from examples.square import run
        with Drone(self.endpoint,self.token) as drone:
            run(drone)
            self.assertEqual(drone.lesson_report('02_square','en')['status'],'passed')

    def test_marker_lesson_from_backend_observations(self):
        from examples.find_marker import run
        with Drone(self.endpoint,self.token) as drone:
            self.assertTrue(run(drone))
            self.assertEqual(drone.lesson_report('03_find_marker','en')['status'],'passed')
