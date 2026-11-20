"""Check child environment isolation without claiming Gazebo execution."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CONTAINER = ROOT/"sim/container"


def test_system_child_drops_vendor_libraries_preserving_simulation_settings():
    environment = dict(os.environ, LD_LIBRARY_PATH="/ros/vendor/lib:/ros/lib",
                       GZ_CONFIG_PATH="/ros/vendor/share/gz", GZ_SIM_RESOURCE_PATH="/px4/models",
                       GZ_PARTITION="zymyr-test", ROS_DOMAIN_ID="17")
    result = subprocess.run(["bash", str(CONTAINER/"system-exec.sh"), sys.executable,
                             "-c", "import os,json;print(json.dumps(dict(os.environ)))"],
                            env=environment, capture_output=True, text=True, check=True)
    child = json.loads(result.stdout)
    assert "LD_LIBRARY_PATH" not in child
    assert child["GZ_CONFIG_PATH"] == "/usr/share/gz"
    assert child["GZ_SIM_RESOURCE_PATH"] == "/px4/models"
    assert child["GZ_PARTITION"] == "zymyr-test"
    assert child["ROS_DOMAIN_ID"] == "17"
    assert environment["LD_LIBRARY_PATH"] == "/ros/vendor/lib:/ros/lib"


def test_ros_parent_keeps_libraries_and_selects_wrapper():
    result = subprocess.run(["bash", "-c",
        'source "$1"; command -v gz; printf "%s" "$LD_LIBRARY_PATH"',
        "test", str(CONTAINER/"gazebo-env.sh")],
        env=dict(os.environ, LD_LIBRARY_PATH="/ros/vendor/lib"),
        capture_output=True, text=True, check=True)
    assert result.stdout.splitlines() == [str(CONTAINER/"bin/gz"), "/ros/vendor/lib"]


def test_child_failure_is_not_hidden():
    result = subprocess.run(["bash", str(CONTAINER/"system-exec.sh"),
                             "bash", "-c", "exit 23"])
    assert result.returncode == 23
