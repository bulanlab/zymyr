"""Export stopped SITL flight logs and build identity; never imply flight success."""
import hashlib
import json
from pathlib import Path
import shutil


def collect(rootfs, build_manifest, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    records = []
    for source, pattern, prefix in ((Path(rootfs)/"log", "*.ulg", "ulog"),
                                    (Path(build_manifest), "*", "build-manifest")):
        for path in sorted(source.rglob(pattern)):
            if not path.is_file() or path.is_symlink():
                continue
            if any(parent.is_symlink() for parent in (path, *path.parents)):
                continue
            relative = Path(prefix)/path.relative_to(source)
            target = destination/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            records.append(dict(path=str(relative), size=target.stat().st_size,
                                sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
    result = dict(files=records, ulog_present=any(x["path"].startswith("ulog/") for x in records),
                  note="Collected after process shutdown. ULog may be incomplete; presence is not flight approval.")
    (destination/"collection.json").write_text(json.dumps(result, indent=2)+"\n")
    return result


if __name__ == "__main__":
    collect("/opt/px4/build/px4_sitl_default/rootfs", "/opt/zymyr/build-manifest",
            "/opt/zymyr/logs/flight-artifacts")
