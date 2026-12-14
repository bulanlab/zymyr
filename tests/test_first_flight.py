"""First-flight procedure: asks before each stage, writes a report, stops on refusal."""
import json
import tempfile
import unittest
from pathlib import Path

from tests.test_sandbox import ServerHarness
from zymyr import first_flight as ff


class FirstFlightTests(unittest.TestCase):
    def setUp(self):
        self.h = ServerHarness()
        self.addCleanup(self.h.server.shutdown)
        self.addCleanup(self.h.halt.set)
        self.saved = {k: dict(v) for k, v in ff.STAGES.items()}
        for v in ff.STAGES.values():
            v["hold"] = 0.3
        self.addCleanup(lambda: (ff.STAGES.clear(), ff.STAGES.update(self.saved)))
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def report(self):
        return json.loads(next(Path(self.tmp.name).glob("*.json")).read_text())

    def test_all_stages_with_confirmation(self):
        asked = []
        code = ff.main([], answer=lambda prompt: asked.append(prompt) or "да",
                       endpoint=self.h.url, token=self.h.token, out_dir=self.tmp.name)
        self.assertEqual(code, 0)
        r = self.report()
        self.assertEqual(r["result"], "all_stages_passed")
        self.assertEqual([s["stage"] for s in r["stages"]], list(ff.STAGES))
        self.assertEqual(len(asked), len(ff.STAGES))
        self.assertEqual(len(r["stages"][-1]["route"]), 4)
        self.assertTrue(self.h.wait_landed())

    def test_operator_refusal_stops_without_flying(self):
        code = ff.main(["--stages", "hover"], answer=lambda prompt: "нет",
                       endpoint=self.h.url, token=self.h.token, out_dir=self.tmp.name)
        self.assertEqual(code, 1)
        self.assertEqual(self.report()["result"], "stopped_by_operator")
        self.assertFalse(any(e["event"] == "command_started" for e in self.h.supervisor.events))

    def test_failed_preflight_never_flies(self):
        self.h.backend.t.battery = 0.3
        code = ff.main([], answer=lambda prompt: "да", endpoint=self.h.url, token=self.h.token, out_dir=self.tmp.name)
        self.assertEqual(code, 1)
        self.assertEqual(self.report()["result"], "preflight_failed")
        self.assertIsNone(self.h.supervisor.session)


if __name__ == "__main__":
    unittest.main()
