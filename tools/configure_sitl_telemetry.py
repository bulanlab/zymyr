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
    # Run 48521505454 (f0af720): battery_simulator's work item stopped running at arming
    # (work_queue average 95.5 Hz vs 100 Hz for its hp_default neighbour, last
    # battery_status at the arming instant) while PX4 kept running, so commander later
    # failed "Battery unhealthy". Also wake the item on vehicle_status (20 Hz in this
    # profile) so a lost interval callout cannot silence the simulated battery. The
    # 100 Hz cadence, drain model, freshness and failsafe thresholds are unchanged.
    "src/modules/simulation/battery_simulator/BatterySimulator.hpp": [
        ("#include <uORB/SubscriptionInterval.hpp>\n",
         "#include <uORB/SubscriptionInterval.hpp>\n#include <uORB/SubscriptionCallback.hpp>\n"),
        ("\tuORB::Subscription _vehicle_status_sub{ORB_ID(vehicle_status)};",
         "\tuORB::SubscriptionCallbackWorkItem _vehicle_status_sub{this, ORB_ID(vehicle_status)}; // ZYMYR SITL"),
        ("\tuint64_t _last_integration_us{0};",
         "\tuint64_t _last_integration_us{0};\n\thrt_abstime _last_run_us{0}; // ZYMYR SITL\n"
         "\thrt_abstime _last_interval_run_us{0}; // ZYMYR SITL\n\thrt_abstime _last_stall_warning_us{0}; // ZYMYR SITL")],
    "src/modules/simulation/battery_simulator/BatterySimulator.cpp": [
        ("\tScheduleOnInterval(BATTERY_SIMLATOR_SAMPLE_INTERVAL_US);\n\treturn true;",
         "\tScheduleOnInterval(BATTERY_SIMLATOR_SAMPLE_INTERVAL_US);\n"
         "\t// ZYMYR SITL: backup wake-up if the interval callout is lost.\n"
         "\treturn _vehicle_status_sub.registerCallback();"),
        ("\tperf_begin(_loop_perf);\n\n\t// Check if parameters have changed",
         "\t// ZYMYR SITL: keep the nominal cadence when both wake-up sources fire, and\n"
         "\t// report when only the vehicle_status backup is still waking this item.\n"
         "\t{\n"
         "\t\tconst hrt_abstime run_us = hrt_absolute_time();\n\n"
         "\t\tif (!_vehicle_status_sub.updated()) {\n"
         "\t\t\t_last_interval_run_us = run_us;\n\n"
         "\t\t} else if (_last_interval_run_us != 0 && run_us > _last_interval_run_us + 1_s\n"
         "\t\t\t   && run_us > _last_stall_warning_us + 10_s) {\n"
         "\t\t\tPX4_WARN(\"ZYMYR SITL: interval wake-up stalled; vehicle_status backup active\");\n"
         "\t\t\t_last_stall_warning_us = run_us;\n"
         "\t\t}\n\n"
         "\t\tif (_last_run_us != 0 && run_us < _last_run_us + BATTERY_SIMLATOR_SAMPLE_INTERVAL_US / 2) {\n"
         "\t\t\treturn;\n"
         "\t\t}\n\n"
         "\t\t_last_run_us = run_us;\n"
         "\t}\n\n"
         "\tperf_begin(_loop_perf);\n\n\t// Check if parameters have changed")],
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
            "battery_simulator_backup_wakeup": "vehicle_status",
            "patched_files": list(pending), "safety_thresholds_changed": False}


if __name__ == "__main__":
    import sys
    print(json.dumps(configure(sys.argv[1]), indent=2))
