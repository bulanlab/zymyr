"""SD card preparation: cloud-init files, release on the boot partition, image injection."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "image"))
import make_sd  # noqa: E402

KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITestKeyOnlyForUnitTests teacher@laptop"


class OverlayTests(unittest.TestCase):
    def test_overlay_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = make_sd.overlay("0.1.0", KEY, tmp, ssid="Class Wi-Fi", wifi_password="long-enough")
            names = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
            self.assertIn("user-data", names)
            self.assertIn("zymyr/zymyr-pi-0.1.0.tar.gz", names)
            self.assertIn("zymyr/firstboot.sh", names)
            ud = (out / "user-data").read_text()
            self.assertTrue(ud.startswith("#cloud-config\n"))
            self.assertIn("lock_passwd: true", ud)
            self.assertIn("ssh_pwauth: false", ud)
            self.assertIn(KEY, ud)
            self.assertIn('"Class Wi-Fi"', (out / "network-config").read_text())
            sha = (out / "zymyr/zymyr-pi-0.1.0.tar.gz.sha256").read_text().split()[0]
            self.assertEqual(sha, make_sd.sha256(out / "zymyr/zymyr-pi-0.1.0.tar.gz"))
            subprocess.run(["bash", "-n", str(out / "zymyr/firstboot.sh")], check=True)

    def test_yaml_parses_when_available(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        data = yaml.safe_load(make_sd.user_data(KEY))
        self.assertEqual(data["users"][0]["ssh_authorized_keys"], [KEY])
        self.assertTrue(data["users"][0]["lock_passwd"])
        net = yaml.safe_load(make_sd.network_config("a: b", "password1"))
        self.assertIn("a: b", net["network"]["wifis"]["wlan0"]["access-points"])

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            make_sd.user_data("not a key")
        with self.assertRaises(ValueError):
            make_sd.user_data(KEY + "\nssh-ed25519 second")
        with self.assertRaises(ValueError):
            make_sd.network_config("wifi", "short")


@unittest.skipUnless(shutil.which("mformat") and shutil.which("mcopy"), "mtools not installed")
class ImageTests(unittest.TestCase):
    def test_injects_into_fat_partition(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            base = tmp / "base.img"
            size = 48 * 1024 * 1024
            base.write_bytes(b"\0" * size)
            start = 2048
            sectors = 40 * 2048
            mbr = bytearray(512)
            mbr[446:462] = bytes([0x80, 0, 0, 0, 0x0c, 0, 0, 0]) + start.to_bytes(4, "little") + sectors.to_bytes(4, "little")
            mbr[510:512] = b"\x55\xaa"
            with open(base, "r+b") as f:
                f.write(mbr)
            subprocess.run(["mformat", "-i", "%s@@%d" % (base, start * 512), "-T", str(sectors), "-h", "64", "-s", "32", "::"],
                           check=True, capture_output=True)
            out = make_sd.image(base, make_sd.sha256(base), "0.1.0", KEY, tmp / "out")
            listing = subprocess.run(["mdir", "-b", "-i", "%s@@%d" % (out, start * 512), "::/zymyr"],
                                     check=True, capture_output=True, text=True).stdout
            self.assertIn("firstboot.sh", listing)
            user = subprocess.run(["mtype", "-i", "%s@@%d" % (out, start * 512), "::/user-data"],
                                  check=True, capture_output=True, text=True).stdout
            self.assertIn("#cloud-config", user)
            self.assertTrue(Path(str(out) + ".sha256").exists())
            with self.assertRaises(SystemExit):
                make_sd.image(base, "0" * 64, "0.1.0", KEY, tmp / "out2")


if __name__ == "__main__":
    unittest.main()
