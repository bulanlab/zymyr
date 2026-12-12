"""Reproducible ZYMYR release for the classroom Raspberry Pi, with update and recovery.

Build (any Linux/macOS host, no network):
    python3 image/release.py build --version 0.1.0 --output artifacts/

On the Pi (Ubuntu 24.04 arm64, Pi 5), as root:
    python3 release.py install zymyr-pi-0.1.0.tar.gz      # first install or update
    python3 release.py rollback                            # recovery: previous release
    python3 release.py status

Releases live side by side in /opt/zymyr/releases/<version>; /opt/zymyr/current is a
symlink switched atomically. An update is verified (SHA-256 manifest), unpacked into a
new directory, health-checked from there, and only then made current. If the health
check fails, the previous release stays current and nothing else changes. `rollback`
switches back to the release that was current before the last update. Old releases
beyond the newest three are removed.

This installs the ZYMYR software only. It does not flash or boot an SD card, and it
does not enable PX4 hardware flight: the service keeps refusing the PX4 backend until
hardware acceptance (docs/acceptance/PRODUCT_COMPLETION.ru.md, P11-P13, P16).
"""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.compile(r"^\d+\.\d+\.\d+([.-][0-9A-Za-z.]+)?$")
KEEP = 3
# What a classroom Pi needs to run the mission service, editor, sandbox and camera feed.
SOURCES = (
    ("sdk/python/zymyr", "sdk/zymyr"),
    ("ros2/zymyr_bridge/zymyr_bridge", "ros2/zymyr_bridge"),
    ("config", "config"),
    ("lessons", "lessons"),
    ("examples", "examples"),
    ("image/runtime", "runtime"),
    ("image/systemd", "systemd"),
    ("image/sandbox", "sandbox"),
)
SKIP = {"__pycache__", ".pytest_cache"}
HEALTH = ("import zymyr, zymyr.server, zymyr.sandbox, zymyr.video, zymyr.mission, zymyr.feedback; "
          "print(zymyr.__version__)")


# ------------------------------------------------------------------ build

def collect_files():
    files = {}
    for source, target in SOURCES:
        base = ROOT / source
        for path in sorted(base.rglob("*")):
            if path.is_file() and not SKIP.intersection(path.parts) and path.suffix != ".pyc":
                files[target + "/" + path.relative_to(base).as_posix()] = path.read_bytes()
    files["release.py"] = Path(__file__).read_bytes()
    return files


def build(version, output):
    if not VERSION.match(version):
        raise ValueError("Version must look like 1.2.3")
    files = collect_files()
    manifest = dict(version=version, files={name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())})
    files["manifest.json"] = (json.dumps(manifest, sort_keys=True, indent=1) + "\n").encode()
    prefix = "zymyr-pi-" + version + "/"
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in sorted(files.items()):
            info = tarfile.TarInfo(prefix + name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            archive.addfile(info, io.BytesIO(data))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    archive_path = output / ("zymyr-pi-" + version + ".tar.gz")
    archive_path.write_bytes(gzip.compress(raw.getvalue(), mtime=0))
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    (output / (archive_path.name + ".sha256")).write_text(digest + "  " + archive_path.name + "\n")
    return archive_path, digest


# ------------------------------------------------------------------ install / update / rollback

def unpack(archive, destination):
    """Extract only regular files under one top directory; refuse anything else."""
    with tarfile.open(archive, "r:gz") as handle:
        members = handle.getmembers()
        tops = {m.name.split("/", 1)[0] for m in members}
        if len(tops) != 1:
            raise ValueError("Archive must contain one release directory")
        top = tops.pop()
        if not top.startswith("zymyr-pi-"):
            raise ValueError("Not a ZYMYR release archive")
        for member in members:
            name = member.name.split("/", 1)[1] if "/" in member.name else ""
            if not member.isfile() or not name or name.startswith("/") or ".." in Path(name).parts:
                raise ValueError("Unsafe archive entry: " + member.name)
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(handle.extractfile(member).read())
    return top[len("zymyr-pi-"):]


def verify(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    expected = manifest["files"]
    # Bytecode written by a running service is not part of the release.
    present = {p.relative_to(directory).as_posix() for p in directory.rglob("*")
               if p.is_file() and "__pycache__" not in p.parts} - {"manifest.json"}
    if present != set(expected):
        raise ValueError("Release files do not match the manifest")
    for name, digest in expected.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Checksum mismatch: " + name)
    if not VERSION.match(manifest["version"]):
        raise ValueError("Invalid release version")
    return manifest["version"]


def health(directory, python=sys.executable):
    """The new release must import and report its version before it becomes current."""
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(directory / "sdk"), "PYTHONNOUSERSITE": "1"}
    result = subprocess.run([python, "-I", "-B", "-c", "import sys; sys.path.insert(0, %r); %s"
                             % (str(directory / "sdk"), HEALTH)],
                            capture_output=True, text=True, timeout=60, env=env)
    return result.returncode == 0, (result.stdout + result.stderr).strip()[-400:]


class Installation:
    def __init__(self, root=Path("/")):
        self.base = Path(root) / "opt/zymyr"
        self.releases = self.base / "releases"
        self.current = self.base / "current"
        self.state_file = self.base / "release-state.json"

    def state(self):
        if self.state_file.exists():
            return json.loads(self.state_file.read_text())
        return dict(current=None, previous=None, history=[])

    def save(self, state):
        temporary = self.state_file.with_suffix(".tmp")
        temporary.write_text(json.dumps(state, indent=1))
        os.replace(temporary, self.state_file)

    def switch(self, version):
        link = self.base / ".current.tmp"
        if link.is_symlink() or link.exists():
            link.unlink()
        os.symlink(Path("releases") / version, link)
        os.replace(link, self.current)   # atomic on POSIX

    def install(self, archive, checker=health):
        archive = Path(archive)
        sums = archive.with_name(archive.name + ".sha256")
        if sums.exists():
            expected = sums.read_text().split()[0]
            if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
                raise ValueError("Archive checksum does not match " + sums.name)
        self.releases.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=self.releases))
        try:
            version = unpack(archive, staging)
            if verify(staging) != version:
                raise ValueError("Archive name and manifest version differ")
            state = self.state()
            if version == state["current"]:
                raise ValueError("Version %s is already current" % version)
            ok, output = checker(staging)
            if not ok:
                raise RuntimeError("Health check failed; %s stays current: %s" % (state["current"], output))
            target = self.releases / version
            if target.exists():
                shutil.rmtree(target)
            os.replace(staging, target)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        state = self.state()
        previous = state["current"]
        self.switch(version)
        state.update(current=version, previous=previous)
        state["history"] = (state.get("history", []) + [dict(action="install", version=version, previous=previous)])[-20:]
        self.save(state)
        self.prune(state)
        return state

    def rollback(self, checker=health):
        state = self.state()
        previous = state.get("previous")
        if not previous or not (self.releases / previous).is_dir():
            raise RuntimeError("No previous release to roll back to")
        verify(self.releases / previous)
        ok, output = checker(self.releases / previous)
        if not ok:
            raise RuntimeError("Previous release failed its health check: " + output)
        self.switch(previous)
        state.update(current=previous, previous=state["current"])
        state["history"] = (state.get("history", []) + [dict(action="rollback", version=previous)])[-20:]
        self.save(state)
        return state

    def prune(self, state):
        keep = {state.get("current"), state.get("previous")}
        installed = sorted((p for p in self.releases.iterdir() if p.is_dir() and not p.name.startswith(".")),
                           key=lambda p: p.stat().st_mtime, reverse=True)
        for path in installed[KEEP:]:
            if path.name not in keep:
                shutil.rmtree(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--version", required=True)
    b.add_argument("--output", type=Path, default=Path("artifacts"))
    i = sub.add_parser("install")
    i.add_argument("archive", type=Path)
    for p in (i, sub.add_parser("rollback"), sub.add_parser("status")):
        p.add_argument("--root", type=Path, default=Path("/"), help="Installation root (tests use a temporary one)")
    args = parser.parse_args(argv)
    if args.command == "build":
        path, digest = build(args.version, args.output)
        print(json.dumps(dict(archive=str(path), sha256=digest)))
        return 0
    if str(args.root) == "/" and hasattr(os, "geteuid") and os.geteuid() != 0 and args.command != "status":
        parser.error("Installing or rolling back requires root")
    installation = Installation(args.root)
    if args.command == "install":
        print(json.dumps(installation.install(args.archive), indent=1))
    elif args.command == "rollback":
        print(json.dumps(installation.rollback(), indent=1))
    else:
        print(json.dumps(installation.state(), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
