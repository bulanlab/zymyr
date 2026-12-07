"""Pinned SITL-only publication profile; never changes estimator or failsafe logic."""
import json
from pathlib import Path

REPLACEMENTS = {
    "src/modules/commander/Commander.cpp": [
        ("// publish states (armed, control_mode, vehicle_status, failure_detector_status) at 2 Hz", "// ZYMYR SITL: publish current states at 20 Hz"),
        ("now >= _vehicle_status.timestamp + 500_ms", "now >= _vehicle_status.timestamp + 50_ms")],
    "src/modules/land_detector/LandDetector.cpp": [
        ("// publish at 1 Hz, very first time, or when the result has changed", "// ZYMYR SITL: publish at 20 Hz or immediately on change"),
        ("hrt_elapsed_time(&_land_detected.timestamp) >= 1_s", "hrt_elapsed_time(&_land_detected.timestamp) >= 50_ms")],
    "src/modules/ekf2/EKF2.cpp": [
        ("// publish at ~ 1 Hz (or immediately if filter control status or fault status changes)", "// ZYMYR SITL: publish at 20 Hz or immediately on status changes"),
        ("timestamp >= _last_status_flags_publish + 1_s", "timestamp >= _last_status_flags_publish + 50_ms")],
}
TOPICS = {"battery_status": ("BatteryStatus", "1."),
          "estimator_status_flags": ("EstimatorStatusFlags", "5."),
          "vehicle_land_detected": ("VehicleLandDetected", "5."),
          "vehicle_status": ("VehicleStatus", "5.")}


def configure(root):
    root = Path(root)
    replacements = dict(REPLACEMENTS)
    replacements["src/modules/uxrce_dds_client/dds_topics.yaml"] = [
        (f"  - topic: /fmu/out/{name}\n    type: px4_msgs::msg::{cls}\n    rate_limit: {rate}",
         f"  - topic: /fmu/out/{name}\n    type: px4_msgs::msg::{cls}\n    rate_limit: 20.")
        for name, (cls, rate) in TOPICS.items()]
    pending = {}
    for path, pairs in replacements.items():
        text = (root/path).read_text()
        for old, new in pairs:
            if text.count(old) != 1:
                raise ValueError(f"Unsupported PX4 source layout: {path}: {old}")
            text = text.replace(old, new)
        pending[path] = text
    # Validate all anchors before writing anything.
    for path, text in pending.items():
        (root/path).write_text(text)
    return {"scope": "SITL only", "publication_rate_hz": 20,
            "patched_files": list(pending), "safety_thresholds_changed": False}


if __name__ == "__main__":
    import sys
    print(json.dumps(configure(sys.argv[1]), indent=2))
