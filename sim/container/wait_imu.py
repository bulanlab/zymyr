"""Gate PX4 startup on advancing raw IMU samples before scheduling consumers."""
import re
import subprocess
import time


def sample_timestamp(text):
    timestamp = re.search(r"^\s*timestamp:\s+(\d+)", text, re.M)
    device = re.search(r"^\s*device_id:\s+(\d+)", text, re.M)
    if not timestamp or not device or int(device[1]) == 0:
        return None
    value = int(timestamp[1])
    return value if value > 0 else None


def wait_imu(listener, timeout=30, *, run=subprocess.run,
             clock=time.monotonic, sleep=time.sleep):
    deadline = clock() + timeout
    previous = {}
    while clock() < deadline:
        current = {}
        for topic in ("sensor_accel", "sensor_gyro"):
            remaining = deadline - clock()
            if remaining <= 0:
                return False
            try:
                result = run([listener, topic, "-n", "1"], capture_output=True,
                             text=True, timeout=min(2, remaining))
            except subprocess.TimeoutExpired:
                continue
            if result.returncode == 0:
                current[topic] = sample_timestamp(result.stdout)
        if all(current.get(t) is not None and previous.get(t) is not None
               and current[t] > previous[t] for t in ("sensor_accel", "sensor_gyro")):
            print("ZYMYR: raw IMU samples are advancing; starting PX4 consumers", flush=True)
            return True
        previous = current
        sleep(min(0.1, max(0, deadline - clock())))
    return False


if __name__ == "__main__":
    import sys
    if not wait_imu(sys.argv[1]):
        print("ZYMYR: raw IMU startup deadline expired", file=sys.stderr, flush=True)
        sys.exit(1)
