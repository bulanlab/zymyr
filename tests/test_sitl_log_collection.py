"""Exercise export with synthetic files, not a PX4 flight."""
import hashlib
from tools.collect_sitl_logs import collect


def test_exports_nested_ulog_and_build_identity(tmp_path):
    root = tmp_path/"rootfs"
    logs = root/"log"/"date"
    logs.mkdir(parents=True)
    (logs/"flight.ulg").write_bytes(b"synthetic")
    (logs/"secret.txt").write_text("excluded")
    manifest = tmp_path/"manifest"
    manifest.mkdir()
    (manifest/"commits.txt").write_text("revision")
    output = tmp_path/"out"
    result = collect(root, manifest, output)
    assert result["ulog_present"]
    assert len(result["files"]) == 2
    assert (output/"ulog/date/flight.ulg").read_bytes() == b"synthetic"
    assert all(x["sha256"] == hashlib.sha256((output/x["path"]).read_bytes()).hexdigest() for x in result["files"])
    assert not (output/"ulog/date/secret.txt").exists()


def test_missing_logs_are_explicit_and_links_excluded(tmp_path):
    root = tmp_path/"rootfs"
    (root/"log").mkdir(parents=True)
    outside = tmp_path/"outside.ulg"
    outside.write_bytes(b"excluded")
    (root/"log/linked.ulg").symlink_to(outside)
    result = collect(root, tmp_path/"missing", tmp_path/"out")
    assert result["files"] == []
    assert result["ulog_present"] is False
