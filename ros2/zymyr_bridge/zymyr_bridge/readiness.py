"""PX4 position/attitude readiness, independent of ROS message transport."""
import math


def position_ready(position, attitude_aligned, reset_detected=False):
    # heading_good_for_control means FINAL in-flight magnetometer alignment in
    # pinned PX4, not initial yaw alignment. Requiring it prevents takeoff.
    # Initial tilt/yaw alignment is read from EstimatorStatusFlags instead.
    return bool(position.xy_valid and position.z_valid and attitude_aligned
                and not reset_detected
                and all(math.isfinite(value) for value in
                        (position.x, position.y, position.z, position.heading)))
