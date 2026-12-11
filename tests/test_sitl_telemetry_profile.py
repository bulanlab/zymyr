"""The SITL-only PX4 source profile must apply exactly or not at all."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "configure_sitl_telemetry", Path(__file__).resolve().parents[1] / "tools/configure_sitl_telemetry.py")
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)


def fake_tree(root, skip=None):
    texts = {path: "".join(old + "\n" for old, _ in pairs) for path, pairs in profile.REPLACEMENTS.items()}
    texts["src/modules/uxrce_dds_client/dds_topics.yaml"] = "".join(
        f"  - topic: /fmu/out/{name}\n    type: px4_msgs::msg::{cls}\n    rate_limit: {rate}\n"
        for name, (cls, rate) in profile.TOPICS.items())
    for path, text in texts.items():
        if path == skip:
            text = text.replace("ScheduleOnInterval", "ScheduleSomethingElse")
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    return texts


def test_profile_applies_battery_backup_wakeup(tmp_path):
    fake_tree(tmp_path)
    result = profile.configure(tmp_path)
    assert result["safety_thresholds_changed"] is False
    cpp = (tmp_path / "src/modules/simulation/battery_simulator/BatterySimulator.cpp").read_text()
    hpp = (tmp_path / "src/modules/simulation/battery_simulator/BatterySimulator.hpp").read_text()
    assert "ScheduleOnInterval(BATTERY_SIMLATOR_SAMPLE_INTERVAL_US)" in cpp  # 100 Hz kept
    assert "return _vehicle_status_sub.registerCallback();" in cpp
    assert "BATTERY_SIMLATOR_SAMPLE_INTERVAL_US / 2" in cpp
    assert "SubscriptionCallbackWorkItem _vehicle_status_sub{this, ORB_ID(vehicle_status)}" in hpp


def test_missing_anchor_writes_nothing(tmp_path):
    battery = "src/modules/simulation/battery_simulator/BatterySimulator.cpp"
    original = fake_tree(tmp_path, skip=battery)
    with pytest.raises(ValueError, match="Unsupported PX4 source layout"):
        profile.configure(tmp_path)
    commander = "src/modules/commander/Commander.cpp"
    assert (tmp_path / commander).read_text() == original[commander]
