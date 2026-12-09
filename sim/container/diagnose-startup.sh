#!/usr/bin/env bash
# Read-only failure snapshots while Gazebo/PX4 are still alive.
# Every probe is bounded; a missing diagnostic must never mask the test failure.
set -u
probe() {
    printf '\n--- %s ---\n' "$*"
    timeout --signal=TERM --kill-after=1 3 "$@"
    printf 'probe exit: %s\n' "$?"
}
probe gz topic -e -t /world/zymyr_cage/stats
probe gz topic -e -t /world/zymyr_cage/model/x500_flow_0/link/base_link/sensor/imu_sensor/imu
probe gz topic -e -t /model/x500_flow_0/pose
probe gz topic -l
probe gz topic -i -t /x500_flow_0/command/motor_speed
probe gz topic -e -t /x500_flow_0/command/motor_speed
probe gz topic -e -t /world/zymyr_cage/pose/info
px4_bin=/opt/px4/build/px4_sitl_default/bin
system_exec=/opt/zymyr/sim/container/system-exec.sh
for topic in sensor_accel sensor_gyro vehicle_imu sensor_combined vehicle_attitude estimator_status_flags vehicle_local_position battery_status vehicle_status vehicle_land_detected; do
    probe "$system_exec" "$px4_bin/px4-listener" "$topic" -n 1
done
for module in sensors ekf2 work_queue; do
    probe "$system_exec" "$px4_bin/px4-$module" status
done
exit 0
