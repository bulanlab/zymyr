"""Pi load report: reads /proc and /sys only, groups ZYMYR processes."""
import tempfile
import unittest
from pathlib import Path

from zymyr import pi_load as pl


def fake_proc(root, total, idle, procs):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / "stat").write_text("cpu  %d 0 0 %d 0 0 0 0 0 0\n" % (total - idle, idle))
    for pid, (cmd, ticks, rss) in procs.items():
        d = root / str(pid)
        d.mkdir(exist_ok=True)
        (d / "cmdline").write_bytes(cmd.replace(" ", "\0").encode())
        fields = ["S"] + ["0"] * 10 + [str(ticks), "0"] + ["0"] * 30
        (d / "stat").write_text("%d (python3) %s\n" % (pid, " ".join(fields)))
        (d / "status").write_text("Name:\tpython3\nVmRSS:\t%d kB\n" % rss)



class PiLoadTests(unittest.TestCase):
    def test_groups_and_cpu_share(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp) / "proc"
            fake_proc(proc, 1000, 800, {10: ("python3 -m zymyr.server", 100, 50000),
                                        11: ("/opt/ros_ws/install/zymyr_bridge/lib/zymyr_bridge/camera", 0, 80000),
                                        12: ("bash", 0, 1000)})
            sysroot = Path(tmp) / "sys"
            (sysroot / "class/thermal/thermal_zone0").mkdir(parents=True)
            (sysroot / "class/thermal/thermal_zone0/temp").write_text("61500\n")

            def advance(_):
                fake_proc(proc, 2000, 1500, {10: ("python3 -m zymyr.server", 150, 50000),
                                             11: ("/opt/ros_ws/install/zymyr_bridge/lib/zymyr_bridge/camera", 100, 80000),
                                             12: ("bash", 0, 1000)})
            r = pl.measure(1, proc=str(proc), sys_root=str(sysroot), sleep=advance)
            cores = r["cores"]
            self.assertAlmostEqual(r["total_cpu_percent"], 30.0)
            self.assertAlmostEqual(r["groups"]["supervisor"]["cpu_percent_of_one_core"], round(5.0 * cores, 1))
            self.assertAlmostEqual(r["groups"]["camera"]["cpu_percent_of_one_core"], round(10.0 * cores, 1))
            self.assertIn("vision", r["missing"])
            self.assertEqual(r["temp_c_max"], 61.5)

    def test_runs_on_this_host(self):
        r = pl.measure(0.2, interval=0.1)
        self.assertIn("total_cpu_percent", r)


if __name__ == "__main__":
    unittest.main()
