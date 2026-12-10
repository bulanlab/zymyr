#!/usr/bin/env bash
# Read-only failure snapshots while Gazebo/PX4 are still alive.
# Every probe is bounded; a missing diagnostic must never mask the test failure.
set -u
probe() {
    printf '\n--- %s ---\n' "$*"
    timeout --signal=TERM --kill-after=1 3 "$@"
    printf 'probe exit: %s\n' "$?"
}
px4_bin=/opt/px4/build/px4_sitl_default/bin
system_exec=/opt/zymyr/sim/container/system-exec.sh
# Battery publication first: two uORB samples one second apart show whether
# PX4 itself still publishes (timestamp advances) or only the DDS link stalls.
probe "$system_exec" "$px4_bin/px4-listener" battery_status -n 1
sleep 1
probe "$system_exec" "$px4_bin/px4-listener" battery_status -n 1
probe "$system_exec" "$px4_bin/px4-listener" vehicle_status -n 1
probe "$system_exec" "$px4_bin/px4-battery_simulator" status
probe "$system_exec" "$px4_bin/px4-uxrce_dds_client" status
for param in BAT1_SOURCE BAT1_N_CELLS BAT1_V_EMPTY BAT1_V_CHARGED SIM_BAT_ENABLE SIM_BAT_DRAIN SIM_BAT_MIN_PCT COM_ARM_BAT_MIN; do
    probe "$system_exec" "$px4_bin/px4-param" show "$param"
done
probe "$system_exec" "$px4_bin/px4-uorb" top -1
probe gz topic -e -n 1 -t /world/zymyr_cage/stats
probe gz topic -e -n 1 -t /world/zymyr_cage/model/x500_flow_0/link/base_link/sensor/imu_sensor/imu
probe gz topic -e -n 1 -t /model/x500_flow_0/pose
probe gz topic -l
probe gz topic -i -t /x500_flow_0/command/motor_speed
probe gz topic -e -n 1 -t /x500_flow_0/command/motor_speed
probe gz topic -e -n 1 -t /world/zymyr_cage/pose/info
for topic in sensor_accel sensor_gyro vehicle_imu sensor_combined vehicle_attitude estimator_status_flags vehicle_local_position battery_status vehicle_status vehicle_land_detected; do
    probe "$system_exec" "$px4_bin/px4-listener" "$topic" -n 1
done
for module in sensors ekf2 work_queue; do
    probe "$system_exec" "$px4_bin/px4-$module" status
done
exit 0
