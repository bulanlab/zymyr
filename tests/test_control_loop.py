"""The control loop must not wait on the event log, and slow iterations are recorded."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from zymyr.core import Supervisor
from zymyr.server import EventLog, control_loop
from zymyr.testing import TestBackend


class ControlLoopTests(unittest.TestCase):
    def test_slow_log_writes_do_not_delay_ticks(self):
        backend = TestBackend()
        supervisor = Supervisor(backend)
        ticks = []
        real_tick = supervisor.tick
        supervisor.tick = lambda: (ticks.append(time.monotonic()), real_tick())
        with tempfile.TemporaryDirectory() as tmp:
            log = EventLog(supervisor, Path(tmp) / "events.json", period=0.01)
            original = Path.write_text

            def slow_write(path, text, *a, **k):
                time.sleep(0.8)  # a stalled disk
                return original(path, text, *a, **k)

            Path.write_text = slow_write
            halt = threading.Event()
            try:
                writer = threading.Thread(target=log.run, args=(halt,), daemon=True)
                writer.start()
                loop = threading.Thread(target=control_loop, args=(backend, supervisor, halt), daemon=True)
                loop.start()
                time.sleep(1.5)
                halt.set()
                loop.join(2)
                writer.join(3)
            finally:
                Path.write_text = original
            gaps = [b - a for a, b in zip(ticks, ticks[1:])]
            self.assertGreater(len(ticks), 30)
            self.assertLess(max(gaps), 0.25, "control ticks waited on the log writer")
            self.assertTrue((Path(tmp) / "events.json").exists())

    def test_stall_is_recorded(self):
        backend = TestBackend()
        supervisor = Supervisor(backend)
        halt = threading.Event()
        calls = []

        def slow_tick():
            calls.append(1)
            if len(calls) == 3:
                time.sleep(0.4)
            if len(calls) > 5:
                halt.set()
        backend.tick = slow_tick
        control_loop(backend, supervisor, halt, period=0.0)
        stalls = [e for e in supervisor.events if e["event"] == "loop_stall"]
        self.assertEqual(len(stalls), 1)
        self.assertGreaterEqual(stalls[0]["backend_ms"], 350)

    def test_log_written_once_per_change(self):
        supervisor = Supervisor(TestBackend())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.json"
            log = EventLog(supervisor, path)
            with supervisor.lock:
                supervisor.event("acquired")
            log.write()
            first = path.stat().st_mtime_ns
            time.sleep(0.01)
            log.write()
            self.assertEqual(path.stat().st_mtime_ns, first)
            self.assertEqual(json.loads(path.read_text())[-1]["event"], "acquired")


if __name__ == "__main__":
    unittest.main()
