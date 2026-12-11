"""Reproducible release, verified install, update with automatic rollback, recovery."""
import gzip
import io
import json
from pathlib import Path
import tarfile

import pytest

from image import release


def build(tmp_path, version):
    out = tmp_path / ("out-" + version)
    return release.build(version, out)[0]


def test_build_is_reproducible_and_complete(tmp_path):
    a = release.build("1.0.0", tmp_path / "a")[0]
    b = release.build("1.0.0", tmp_path / "b")[0]
    assert a.read_bytes() == b.read_bytes()
    with tarfile.open(a) as archive:
        names = {m.name for m in archive.getmembers()}
        assert all(m.isfile() and m.mtime == 0 and m.uid == 0 for m in archive.getmembers())
    for needed in ("sdk/zymyr/server.py", "sdk/zymyr/static/editor.js", "ros2/zymyr_bridge/camera_feed.py",
                   "config/markers.json", "sandbox/zymyr-sandbox.nft", "release.py", "manifest.json"):
        assert "zymyr-pi-1.0.0/" + needed in names
    assert not any("__pycache__" in n for n in names)


def test_install_update_and_recovery(tmp_path):
    root = tmp_path / "pi"
    installation = release.Installation(root)
    v1, v2 = build(tmp_path, "1.0.0"), build(tmp_path, "1.1.0")
    state = installation.install(v1)
    assert state["current"] == "1.0.0" and state["previous"] is None
    assert (root / "opt/zymyr/current").resolve() == (root / "opt/zymyr/releases/1.0.0").resolve()
    # The installed release really runs: health check imports it from its own directory.
    ok, output = release.health(root / "opt/zymyr/current")
    assert ok and output.endswith("0.1.0a1"), output
    state = installation.install(v2)
    assert (state["current"], state["previous"]) == ("1.1.0", "1.0.0")
    state = installation.rollback()
    assert (state["current"], state["previous"]) == ("1.0.0", "1.1.0")
    assert (root / "opt/zymyr/current").resolve().name == "1.0.0"
    with pytest.raises(ValueError):
        installation.install(v1)          # already current


def test_failed_health_check_keeps_the_running_release(tmp_path):
    root = tmp_path / "pi"
    installation = release.Installation(root)
    installation.install(build(tmp_path, "1.0.0"))
    with pytest.raises(RuntimeError, match="1.0.0 stays current"):
        installation.install(build(tmp_path, "2.0.0"), checker=lambda path: (False, "ImportError"))
    assert installation.state()["current"] == "1.0.0"
    assert (root / "opt/zymyr/current").resolve().name == "1.0.0"
    assert not (root / "opt/zymyr/releases/2.0.0").exists()
    assert not [p for p in (root / "opt/zymyr/releases").iterdir() if p.name.startswith(".staging")]


def test_broken_release_in_place_cannot_be_rolled_back_to(tmp_path):
    root = tmp_path / "pi"
    installation = release.Installation(root)
    installation.install(build(tmp_path, "1.0.0"))
    installation.install(build(tmp_path, "1.1.0"))
    (root / "opt/zymyr/releases/1.0.0/sdk/zymyr/core.py").write_text("tampered")
    with pytest.raises(ValueError, match="Checksum mismatch"):
        installation.rollback()
    assert installation.state()["current"] == "1.1.0"


def test_tampered_or_unsafe_archives_are_refused(tmp_path):
    installation = release.Installation(tmp_path / "pi")
    archive = build(tmp_path, "1.0.0")
    tampered = tmp_path / "zymyr-pi-1.0.0.tar.gz"
    tampered.write_bytes(archive.read_bytes()[:-10] + b"0123456789")
    (tmp_path / "zymyr-pi-1.0.0.tar.gz.sha256").write_text("0" * 64 + "  zymyr-pi-1.0.0.tar.gz\n")
    with pytest.raises(Exception):
        installation.install(tampered)

    def archive_with(name, data=b"x", kind=tarfile.REGTYPE):
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as handle:
            info = tarfile.TarInfo(name)
            info.type = kind
            info.size = len(data) if kind == tarfile.REGTYPE else 0
            handle.addfile(info, io.BytesIO(data) if kind == tarfile.REGTYPE else None)
        path = tmp_path / ("bad-%d.tar.gz" % abs(hash(name + str(kind))))
        path.write_bytes(gzip.compress(raw.getvalue()))
        return path

    for bad in (archive_with("zymyr-pi-9.9.9/../../etc/passwd"),
                archive_with("zymyr-pi-9.9.9/link", kind=tarfile.SYMTYPE),
                archive_with("other/file")):
        with pytest.raises(ValueError):
            installation.install(bad)
    assert installation.state()["current"] is None


def test_old_releases_are_pruned(tmp_path):
    installation = release.Installation(tmp_path / "pi")
    for minor in range(5):
        installation.install(build(tmp_path, "1.%d.0" % minor))
    kept = sorted(p.name for p in (tmp_path / "pi/opt/zymyr/releases").iterdir())
    assert len(kept) == release.KEEP and "1.4.0" in kept and "1.3.0" in kept


def test_cli_build_and_status(tmp_path, capsys):
    assert release.main(["build", "--version", "0.2.0", "--output", str(tmp_path)]) == 0
    built = json.loads(capsys.readouterr().out)
    assert Path(built["archive"]).exists() and len(built["sha256"]) == 64
    assert release.main(["status", "--root", str(tmp_path / "pi")]) == 0
    assert json.loads(capsys.readouterr().out)["current"] is None
    with pytest.raises(ValueError):
        release.build("latest", tmp_path)
