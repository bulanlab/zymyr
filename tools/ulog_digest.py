"""Print a compact, read-only timeline of the newest SITL flight for CI logs.

Diagnostic only: summarises the exported PX4 ULog, supervisor events and the
independent Gazebo truth recorded by the mission tests. It never influences a
test verdict. Works with partially written logs and missing topics.
"""
import json
import math
import sys
from pathlib import Path

LOGS = Path("/opt/zymyr/logs")
TOPICS = ["vehicle_status", "battery_status", "vehicle_visual_odometry", "estimator_status_flags",
          "vehicle_local_position", "actuator_motors", "vehicle_land_detected", "trajectory_setpoint",
          "vehicle_local_position_setpoint", "estimator_aid_src_ev_pos", "estimator_aid_src_ev_hgt",
          "estimator_event_flags", "system_power", "sensor_gyro_fft", "manual_control_setpoint"]
FLAGS = ["cs_ev_pos", "cs_ev_hgt", "cs_rng_hgt", "cs_baro_hgt", "cs_opt_flow", "cs_in_air"]


def series(ulog, name, instance=0):
    for data in ulog.data_list:
        if data.name == name and data.multi_id == instance:
            return data.data
    return None


def at(data, field, t_us):
    """Last value of field at or before t_us (or None)."""
    if data is None or field not in data:
        return None
    stamps = data["timestamp"]
    lo, hi = 0, len(stamps)
    while lo < hi:
        mid = (lo + hi) // 2
        if stamps[mid] <= t_us:
            lo = mid + 1
        else:
            hi = mid
    return None if lo == 0 else data[field][lo - 1]


def lag_ms(data, t_us):
    """PX4 receive time minus sample time of the last external-vision message."""
    stamp, sample = at(data, "timestamp", t_us), at(data, "timestamp_sample", t_us)
    if stamp is None or sample is None:
        return None
    return (int(stamp) - int(sample)) / 1000.0


def count(data, start, end):
    if data is None:
        return 0
    return int(sum(1 for t in data["timestamp"] if start < t <= end))


def fmt(value, digits=2):
    if value is None:
        return "-"
    if isinstance(value, float) and not math.isfinite(value):
        return "nan"
    if isinstance(value, (bool,)) or (hasattr(value, "dtype") and value.dtype == bool):
        return "1" if value else "0"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() and abs(number) < 1e6 else f"{number:.{digits}f}"


def digest(path, out=print, step_s=0.5, before_s=3.0, max_rows=90):
    from pyulog import ULog
    ulog = ULog(str(path), TOPICS)
    status = series(ulog, "vehicle_status")
    if status is None:
        out("digest: vehicle_status missing in", path)
        return
    arming = [(int(t), int(s)) for t, s in zip(status["timestamp"], status["arming_state"])]
    # One log may hold several flights (SDLOG_MODE=2): analyse the last arming.
    armed_at = next((t for (t, s), (_, p) in zip(reversed(arming), reversed([(0, 0)] + arming[:-1]))
                     if s == 2 and p != 2), None)
    start = max(0, (armed_at if armed_at is not None else arming[0][0]) - int(before_s * 1e6))
    end = int(ulog.last_timestamp)
    battery, odom = series(ulog, "battery_status"), series(ulog, "vehicle_visual_odometry")
    flags, local = series(ulog, "estimator_status_flags"), series(ulog, "vehicle_local_position")
    motors, land = series(ulog, "actuator_motors"), series(ulog, "vehicle_land_detected")
    setpoint = series(ulog, "trajectory_setpoint")
    ev_aid = series(ulog, "estimator_aid_src_ev_pos")
    params = {k: ulog.initial_parameters.get(k) for k in ("MPC_THR_HOVER", "MPC_USE_HTE", "SIM_GZ_EC_MAX1", "EKF2_HGT_REF")}
    out("params " + json.dumps(params))
    out(f"digest: {path.name} armed_at={fmt(armed_at / 1e6 if armed_at else None)}s "
        f"end={end / 1e6:.2f}s battery_msgs={0 if battery is None else len(battery['timestamp'])}")
    out("t_rel  arm nav | bat_n bat_age | ev_n | " + " ".join(f[3:] for f in FLAGS) +
        " | x y xsp ysp hdg ysp_yaw | z vz zsp | xyR zR | m0 m1 m2 m3 | land maybe gc | ev_lag_ms ev_fused ev_rej")
    t = start
    rows = 0
    while t <= end and rows < max_rows:
        nxt = t + int(step_s * 1e6)
        bat_t = at(battery, "timestamp", nxt)
        row = [f"{(nxt - (armed_at or start)) / 1e6:6.2f}",
               fmt(at(status, "arming_state", nxt)), fmt(at(status, "nav_state", nxt)), "|",
               str(count(battery, t, nxt)), fmt(None if bat_t is None else (nxt - bat_t) / 1e6), "|",
               str(count(odom, t, nxt)), "|",
               " ".join(fmt(at(flags, f, nxt)) for f in FLAGS), "|",
               fmt(at(local, "x", nxt)), fmt(at(local, "y", nxt)), fmt(at(setpoint, "position[0]", nxt)),
               fmt(at(setpoint, "position[1]", nxt)), fmt(at(local, "heading", nxt)), fmt(at(setpoint, "yaw", nxt)), "|",
               fmt(at(local, "z", nxt)), fmt(at(local, "vz", nxt)), fmt(at(setpoint, "position[2]", nxt)), "|",
               fmt(at(local, "xy_reset_counter", nxt)), fmt(at(local, "z_reset_counter", nxt)), "|",
               " ".join(fmt(at(motors, f"control[{i}]", nxt)) for i in range(4)), "|",
               fmt(at(land, "landed", nxt)), fmt(at(land, "maybe_landed", nxt)), fmt(at(land, "ground_contact", nxt)), "|",
               fmt(lag_ms(odom, nxt)), fmt(at(ev_aid, "fused", nxt)), fmt(at(ev_aid, "innovation_rejected", nxt))]
        out(" ".join(row))
        t = nxt
        rows += 1
    origin = armed_at or start
    events = series(ulog, "estimator_event_flags")
    if events is not None:
        names = [k for k in events if k not in ("timestamp", "timestamp_sample") and not k.endswith("_changes")]
        shown = 0
        for i, stamp in enumerate(events["timestamp"]):
            if stamp < start or shown >= 40:
                continue
            active = [k for k in names if events[k][i]]
            if active:
                shown += 1
                out(f"ekf_event {(int(stamp) - origin) / 1e6:7.2f} " + ",".join(active))
    if flags is not None:
        keys = [k for k in flags if k.startswith("cs_")]
        previous = None
        for i, stamp in enumerate(flags["timestamp"]):
            state = {k: bool(flags[k][i]) for k in keys}
            if previous is not None and stamp >= start:
                changed = [("+" if state[k] else "-") + k[3:] for k in keys if state[k] != previous[k]]
                if changed:
                    out(f"ekf_flags {(int(stamp) - origin) / 1e6:7.2f} " + " ".join(changed))
            previous = state
    if local is not None:
        last = None
        for i, stamp in enumerate(local["timestamp"]):
            counters = (int(local["xy_reset_counter"][i]), int(local["z_reset_counter"][i]))
            if last is not None and counters != last and stamp >= start:
                out(f"reset {(int(stamp) - origin) / 1e6:7.2f} xy/z {last}->{counters} "
                    f"delta_xy=({fmt(local['delta_xy[0]'][i])},{fmt(local['delta_xy[1]'][i])}) delta_z={fmt(local['delta_z'][i])} "
                    f"dist_bottom={fmt(local['dist_bottom'][i])} z={fmt(local['z'][i])}")
            last = counters
    # Last publication of each hp_default work-queue product: a common stop time
    # means the shared thread stalled rather than one module.
    for name in ("battery_status", "system_power", "sensor_gyro_fft", "manual_control_setpoint"):
        data = series(ulog, name)
        if data is None or not len(data["timestamp"]):
            out(f"hp_default {name}: not logged")
            continue
        last = int(data["timestamp"][-1])
        out(f"hp_default {name}: last={(last - origin) / 1e6:7.2f}s rel_arm, gap_to_end={(end - last) / 1e6:6.2f}s")
    for message in ulog.logged_messages[-40:]:
        out(f"px4 {message.timestamp / 1e6:8.2f} {message.log_level_str()} {message.message}")


def supervisor_events(out=print, limit=25):
    path = LOGS / "events.json"
    try:
        events = json.loads(path.read_text())
    except (OSError, ValueError):
        out("events: unavailable")
        return
    for event in events[-limit:]:
        out("event " + json.dumps(event, default=str)[:220])


def truth(out=print):
    for path in sorted(LOGS.glob("missions/*/truth.json")):
        try:
            samples = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        rows = [s for s in samples if isinstance(s, (list, tuple)) and len(s) >= 4]
        zs = [s[3] for s in rows]
        if zs:
            out(f"truth {path.parent.name}: samples={len(zs)} z_first={zs[0]:.3f} z_min={min(zs):.3f} z_max={max(zs):.3f}"
                f" xy_first=({rows[0][1]:.3f},{rows[0][2]:.3f}) xy_last=({rows[-1][1]:.3f},{rows[-1][2]:.3f})")


def main(argv):
    out = lambda *parts: print("[digest]", *parts, file=sys.stderr, flush=True)
    supervisor_events(out)
    truth(out)
    logs = sorted(Path(argv[1] if len(argv) > 1 else "/opt/px4/build/px4_sitl_default/rootfs/log").rglob("*.ulg"),
                  key=lambda p: p.stat().st_mtime)
    if not logs:
        out("digest: no ULog found")
        return 0
    try:
        digest(logs[-1], out)
    except Exception as exc:  # Diagnostics must never mask the real result.
        out(f"digest failed: {type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
