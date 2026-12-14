"""Measure CPU, memory and temperature of the ZYMYR processes on the Raspberry Pi.

    python3 -m zymyr.pi_load --seconds 60            # while the drone is idle
    python3 -m zymyr.pi_load --seconds 60 --label hover

Run it once idle and once during a hover with the camera on; the report answers the open
question "how much CPU does the camera process take on the Pi". Read-only: it only reads
/proc and /sys. Writes artifacts/pi-load/<label>-<time>.json.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

GROUPS = {
    "supervisor": ("zymyr.server",),
    "vision": ("zymyr_bridge/vision", "vision_node"),
    "camera": ("zymyr_bridge/camera", "camera_feed"),
    "led": ("zymyr_bridge/led", "led_node"),
    "student_api": ("student_api",),
    "dds_agent": ("MicroXRCEAgent",),
    "student_programs": ("_sandbox_child",),
}


def read_cpu_total(proc):
    fields = Path(proc, "stat").read_text().splitlines()[0].split()[1:]
    values = [int(v) for v in fields]
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return sum(values), idle


def read_processes(proc):
    """pid -> (cmdline, utime+stime ticks, rss kB)."""
    out = {}
    for entry in Path(proc).iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmd = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
            stat = (entry / "stat").read_text()
            after = stat[stat.rindex(")") + 2:].split()
            ticks = int(after[11]) + int(after[12])
            rss = 0
            for line in (entry / "status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    rss = int(line.split()[1])
            out[int(entry.name)] = (cmd, ticks, rss)
        except (OSError, ValueError, IndexError):
            continue
    return out


def group_of(cmd):
    for name, patterns in GROUPS.items():
        if any(p in cmd for p in patterns):
            return name
    return None


def temperature(sys_root):
    try:
        return int(Path(sys_root, "class/thermal/thermal_zone0/temp").read_text().strip()) / 1000
    except (OSError, ValueError):
        return None


def throttled(sys_root):
    # Pi firmware exposes under-voltage/throttling as a bit field on some kernels.
    try:
        return Path(sys_root, "devices/platform/soc/soc:firmware/get_throttled").read_text().strip()
    except OSError:
        return None


def measure(seconds, interval=1.0, proc="/proc", sys_root="/sys", sleep=time.sleep):
    cores = os.cpu_count() or 1
    total0, idle0 = read_cpu_total(proc)
    procs0 = read_processes(proc)
    samples = []
    for _ in range(max(1, int(seconds / interval))):
        sleep(interval)
        samples.append(dict(temp_c=temperature(sys_root)))
    total1, idle1 = read_cpu_total(proc)
    procs1 = read_processes(proc)
    elapsed = max(1, total1 - total0)  # jiffies across all cores
    groups = {}
    for pid, (cmd, ticks, rss) in procs1.items():
        name = group_of(cmd)
        if name is None:
            continue
        before = procs0.get(pid, (cmd, ticks, rss))[1]
        g = groups.setdefault(name, dict(cpu_percent_of_one_core=0.0, rss_mb=0.0, processes=0))
        g["cpu_percent_of_one_core"] += 100.0 * (ticks - before) * cores / elapsed
        g["rss_mb"] += rss / 1024
        g["processes"] += 1
    for g in groups.values():
        g["cpu_percent_of_one_core"] = round(g["cpu_percent_of_one_core"], 1)
        g["rss_mb"] = round(g["rss_mb"], 1)
    temps = [s["temp_c"] for s in samples if s["temp_c"] is not None]
    return dict(seconds=seconds, cores=cores,
                total_cpu_percent=round(100.0 * (1 - (idle1 - idle0) / elapsed), 1),
                groups=groups, missing=sorted(set(GROUPS) - set(groups)),
                temp_c_max=max(temps) if temps else None, throttled=throttled(sys_root))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only CPU/memory/temperature report")
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--label", default="idle")
    parser.add_argument("--out", default="artifacts/pi-load")
    args = parser.parse_args(argv)
    report = dict(label=args.label, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **measure(args.seconds))
    Path(args.out).mkdir(parents=True, exist_ok=True)
    path = Path(args.out) / ("%s-%s.json" % (args.label, time.strftime("%Y%m%d-%H%M%S")))
    path.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print("Report:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
