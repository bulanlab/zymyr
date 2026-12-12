#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/jazzy/setup.bash
source /opt/ros_ws/install/setup.bash
source /opt/px4/build/px4_sitl_default/rootfs/gz_env.sh
source /opt/zymyr/sim/container/gazebo-env.sh
export PX4_SYS_AUTOSTART=4021 PX4_SIM_MODEL=gz_x500_flow
export PX4_GZ_STANDALONE=1 PX4_GZ_WORLD=zymyr_cage HEADLESS=1
export GZ_IP=127.0.0.1 ROS_LOCALHOST_ONLY=1 ZYMYR_SITL=1
export PYTHONPATH="/opt/zymyr/sdk/python:/opt/zymyr:${PYTHONPATH:-}"
export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
export XDG_RUNTIME_DIR=/tmp/zymyr-runtime
mkdir -p "$XDG_RUNTIME_DIR" /opt/zymyr/logs
export ZYMYR_TOKEN="${ZYMYR_TOKEN:-$(python3 -c 'import secrets; print(secrets.token_hex(32))')}"
# SITL-only profile: no physical RC; never copy this setting onto a drone.
export PX4_PARAM_COM_RC_IN_MODE=4 PX4_PARAM_COM_OF_LOSS_T=0.5 PX4_PARAM_COM_OBL_RC_ACT=4
# SITL only: allow the battery-failure acceptance test (M04) to inject an empty battery
# through PX4's own failure command. Thresholds and failsafe actions are unchanged.
export PX4_PARAM_SYS_FAILURE_EN=1
export PX4_PARAM_EKF2_OF_CTRL=1 PX4_PARAM_EKF2_RNG_CTRL=2 PX4_PARAM_EKF2_EV_CTRL=3
# Indoor vision reference: stable ArUco vertical pose anchors height; GNSS is unavailable.
export PX4_PARAM_EKF2_HGT_REF=3 PX4_PARAM_EKF2_GPS_CTRL=0
export PX4_PARAM_MPC_XY_VEL_MAX=0.5 PX4_PARAM_MPC_Z_VEL_MAX_UP=0.5 PX4_PARAM_MPC_Z_VEL_MAX_DN=0.4
# SITL model calibration, not a limit: hover thrust for the simulated x500_flow
# (frame, flow, rangefinder, ZYMYR camera) from its model files. The generic 0.60
# default plus on-ground hover-thrust learning kept takeoff below lift-off thrust
# for the whole unchanged command deadline at CI real-time factors.
hover_thrust=$(python3 /opt/zymyr/tools/sitl_hover_thrust.py \
    --models /opt/px4/Tools/simulation/gz/models --model x500_flow \
    --airframe /opt/px4/build/px4_sitl_default/etc/init.d-posix/airframes/4001_gz_x500 \
    --world /opt/zymyr/sim/worlds/cage.sdf --report /opt/zymyr/logs/hover-thrust.json) || {
    echo "Cannot derive SITL hover thrust from the vehicle model" >&2
    exit 1
}
export PX4_PARAM_MPC_THR_HOVER="$hover_thrust" PX4_PARAM_MPC_USE_HTE=0
# SITL only: log from boot instead of starting a full ULog at every arming. The start-up
# burst coincided with external-vision gaps right after arming (EKF reset, POSITION_INVALID,
# run on a62508c). Logging content and flight checks are unchanged.
export PX4_PARAM_SDLOG_MODE=2
chmod 700 "$XDG_RUNTIME_DIR"
# Fail before starting flight processes when CLI discovery is incomplete.
{
    command -v gz
    printf 'Gazebo CLI uses an isolated system-library environment\n'
    gz sim --versions || true
} > /opt/zymyr/logs/gazebo-cli.log 2>&1
if ! grep -Eq '(^|[^0-9])8\.[0-9]+' /opt/zymyr/logs/gazebo-cli.log; then
    cat /opt/zymyr/logs/gazebo-cli.log >&2
    echo "Gazebo Harmonic CLI is unavailable" >&2
    exit 1
fi
# Resolve transport symbols eagerly, before waiting for a world service.
if ! LD_BIND_NOW=1 /opt/zymyr/sim/container/system-exec.sh \
    /usr/libexec/gz/transport13/gz-transport-service --version \
    > /opt/zymyr/logs/gazebo-transport.log 2>&1; then
    cat /opt/zymyr/logs/gazebo-transport.log >&2
    exit 1
fi
pids=()
motor_observer_pid=
cleanup() {
    if [[ -n "$motor_observer_pid" ]]; then
        kill -TERM "$motor_observer_pid" 2>/dev/null || true
        wait "$motor_observer_pid" 2>/dev/null || true
    fi
    trap - EXIT INT TERM
    if ((${#pids[@]})); then
        kill -TERM "${pids[@]}" 2>/dev/null || true
        sleep 2
        kill -KILL "${pids[@]}" 2>/dev/null || true
        wait "${pids[@]}" 2>/dev/null || true
    fi
    python3 /opt/zymyr/tools/collect_sitl_logs.py > /opt/zymyr/logs/collection.log 2>&1 || {
        echo "Flight log export failed; inspect collection.log" >&2
    }
    # Read-only flight timeline for CI logs; never affects the verdict.
    timeout 60 /opt/px4-build-env/bin/python /opt/zymyr/tools/ulog_digest.py >&2 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
start() {
    local name="$1"; shift
    "$@" > "/opt/zymyr/logs/$name.log" 2>&1 &
    pids+=("$!")
}
start agent MicroXRCEAgent udp4 -p 8888
start gazebo stdbuf -oL -eL gz sim -v 4 -s -r --headless-rendering /opt/zymyr/sim/worlds/cage.sdf
# PX4 has a short internal startup timeout. Wait for its actual prerequisite
# before launching it; this changes startup sequencing, never flight limits.
gazebo_pid=${pids[1]}
world_ready=false
for attempt in {1..60}; do
    if ! kill -0 "$gazebo_pid" 2>/dev/null; then
        echo "Gazebo exited during world initialization" >&2
        break
    fi
    timeout 3 gz service -i --service /world/zymyr_cage/scene/info > /opt/zymyr/logs/world-discovery.log 2>&1 || true
    if grep -q 'Service providers' /opt/zymyr/logs/world-discovery.log; then
        world_ready=true
        break
    fi
    sleep 1
done
if [[ "$world_ready" != true ]]; then
    cat /opt/zymyr/logs/world-discovery.log /opt/zymyr/logs/gazebo.log >&2
    echo "Gazebo scene service unavailable; PX4 was not started" >&2
    exit 1
fi
# Preserve upstream startup, adding a bounded raw-sensor gate before consumers.
# Gazebo clock and sensor discovery are asynchronous on software-rendered hosts.
python3 - <<'PY_STARTUP'
from pathlib import Path
source = Path('/opt/px4/build/px4_sitl_default/etc/init.d-posix/rcS')
text = source.read_text()
anchor = '\nload_mon start\n'
if text.count(anchor) != 1:
    raise SystemExit('Unsupported PX4 startup layout: expected one load_mon anchor')
gate = ('\npython3 /opt/zymyr/sim/container/wait_imu.py '
        '/opt/px4/build/px4_sitl_default/bin/px4-listener || exit 1\n')
Path('/tmp/zymyr-rcS').write_text(text.replace(anchor, gate + anchor))
PY_STARTUP
(
    cd /opt/px4/build/px4_sitl_default/rootfs
    exec /opt/zymyr/sim/container/system-exec.sh ../bin/px4 -d -s /tmp/zymyr-rcS /opt/px4/build/px4_sitl_default/etc
) > /opt/zymyr/logs/px4.log 2>&1 &
pids+=("$!")
start camera_bridge ros2 run ros_gz_bridge parameter_bridge \
    '/zymyr/down/image@sensor_msgs/msg/Image[gz.msgs.Image' \
    '/zymyr/down/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo' \
    '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock' \
    '/model/x500_flow_0/pose@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V' \
    --ros-args -r /model/x500_flow_0/pose:=/zymyr/truth
start vision ros2 run zymyr_bridge vision --ros-args -p use_sim_time:=true
start led ros2 run zymyr_bridge led
# The camera process for the browser view and drone.photo() is NOT started here: on the
# 4-core CI runner it costs enough CPU (every ~1 MB frame is delivered to it) to open
# 0.2-0.3 s gaps in the localisation camera stream, which makes EKF restart vision fusion
# on the ground. sim/checks/test_safety.py starts it only for the photo/video check.
start supervisor bash /opt/zymyr/sim/container/run_supervisor.sh --backend px4 --log /opt/zymyr/logs/events.json \
    --video-dir /dev/shm/zymyr-video --photo-dir /opt/zymyr/logs/photos
# Required ground link for unattended SITL; faults stop its heartbeat and the run.
start ground_station bash /opt/zymyr/sim/container/run_ground_station.sh /opt/px4-build-env/bin/python /opt/zymyr/sim/container/ground_station.py
# Capture the exact PX4 ESC transport channel throughout the flight attempt.
# This observer is diagnostic only and cannot authorize flight or block cleanup.
timeout --signal=TERM --kill-after=1 150 gz topic -e -t /x500_flow_0/command/motor_speed \
    > /opt/zymyr/logs/motor-commands.log 2>&1 &
motor_observer_pid=$!
python3 /opt/zymyr/sim/checks/ready.py "$@" &
command_pid=$!
pids+=("$command_pid")
set +e
wait -n -p finished_pid "${pids[@]}"
status=$?
set -e
if [[ "$finished_pid" != "$command_pid" ]]; then
    echo "A required process exited before the requested command finished" >&2
    status=1
fi
if ((status != 0)); then
    timeout --signal=TERM --kill-after=2 55 bash /opt/zymyr/sim/container/diagnose-startup.sh \
        > /opt/zymyr/logs/startup-diagnostics.log 2>&1 || true
    for log in /opt/zymyr/logs/*.log; do
        echo "$log" >&2
        if [[ "$log" == */startup-diagnostics.log ]]; then
            head -c 200000 "$log" >&2
        else
            tail -n 60 "$log" >&2
        fi
    done
fi
exit "$status"
