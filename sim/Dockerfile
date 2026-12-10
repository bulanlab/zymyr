# syntax=docker/dockerfile:1
# Candidate build. Freeze base digest and package snapshots after Linux acceptance.
FROM ros:jazzy-ros-base-noble
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive GZ_DISTRO=harmonic
ARG PX4_COMMIT=d6f12ad1c4f70ad3230afd7d86e971421e02fef4
ARG PX4_MSGS_COMMIT=86d8239e962f6939e05c3737784f60c02fa884db
ARG AGENT_COMMIT=73622810d984349b80bbac0ef55fc0b694d62222
ARG BUILD_JOBS=2

RUN apt-get update && apt-get install -y --no-install-recommends \
    git ca-certificates curl sudo gnupg lsb-release python3-venv \
    python3-colcon-common-extensions python3-opencv libgl1-mesa-dri \
    libegl1 mesa-utils tini python3-pytest ros-jazzy-ros-gz-bridge && rm -rf /var/lib/apt/lists/*

COPY tools/configure_sitl_telemetry.py /opt/zymyr/configure_sitl_telemetry.py

# PX4's release installer supplies the official Harmonic development dependencies.
# Keep its Python build dependencies isolated from ROS and distro NumPy/OpenCV.
RUN git clone --no-checkout https://github.com/PX4/PX4-Autopilot.git /opt/px4 \
    && cd /opt/px4 && git checkout "$PX4_COMMIT" \
    && git submodule update --init --recursive \
    && test "$(git -C Tools/simulation/gz rev-parse HEAD)" = b6127f4ec20de867e215fb5f78ae88b80f371909 \
    && mkdir -p /opt/zymyr/build-manifest \
    && python3 /opt/zymyr/configure_sitl_telemetry.py /opt/px4 > /opt/zymyr/build-manifest/sitl-telemetry-profile.json \
    && python3 -m venv /opt/px4-build-env \
    && PATH="/opt/px4-build-env/bin:$PATH" RUNS_IN_DOCKER=true bash Tools/setup/ubuntu.sh --no-nuttx \
    && PATH="/opt/px4-build-env/bin:$PATH" make -j"$BUILD_JOBS" px4_sitl_default \
    && PATH="/opt/px4-build-env/bin:$PATH" cmake --build build/px4_sitl_default --target px4_gz_plugins -j "$BUILD_JOBS"

RUN git clone --no-checkout https://github.com/eProsima/Micro-XRCE-DDS-Agent.git /opt/xrce-agent \
    && cd /opt/xrce-agent && git checkout "$AGENT_COMMIT" \
    && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    && cmake --build build -j "$BUILD_JOBS" \
    && cmake --install build && ldconfig

RUN mkdir -p /opt/ros_ws/src \
    && git clone --no-checkout https://github.com/PX4/px4_msgs.git /opt/ros_ws/src/px4_msgs \
    && cd /opt/ros_ws/src/px4_msgs && git checkout "$PX4_MSGS_COMMIT" \
    && source /opt/ros/jazzy/setup.bash \
    && cd /opt/ros_ws && colcon build --packages-select px4_msgs \
    && mkdir -p /opt/zymyr/build-manifest \
    && dpkg-query -W > /opt/zymyr/build-manifest/apt-packages.tsv \
    && /opt/px4-build-env/bin/pip freeze > /opt/zymyr/build-manifest/px4-python.txt \
    && git -C /opt/px4 submodule status --recursive > /opt/zymyr/build-manifest/px4-submodules.txt \
    && printf '%s\n' "$PX4_COMMIT" "$PX4_MSGS_COMMIT" "$AGENT_COMMIT" > /opt/zymyr/build-manifest/source-commits.txt

COPY sdk /opt/zymyr/sdk
COPY ros2/zymyr_bridge /opt/ros_ws/src/zymyr_bridge
RUN source /opt/ros/jazzy/setup.bash && source /opt/ros_ws/install/setup.bash \
    && cd /opt/ros_ws && colcon build --packages-select zymyr_bridge
COPY tools /opt/zymyr/tools
COPY config /opt/zymyr/config
COPY examples /opt/zymyr/examples
COPY lessons /opt/zymyr/lessons
COPY tests /opt/zymyr/tests
COPY pytest.ini /opt/zymyr/pytest.ini
COPY sim /opt/zymyr/sim
RUN chmod +x /opt/zymyr/sim/container/system-exec.sh /opt/zymyr/sim/container/bin/gz
# Test the same sourced environment used at runtime, not the bare build shell.
RUN source /opt/ros/jazzy/setup.bash && source /opt/ros_ws/install/setup.bash \
    && source /opt/px4/build/px4_sitl_default/rootfs/gz_env.sh \
    && source /opt/zymyr/sim/container/gazebo-env.sh \
    && gz sim --versions | grep -E '(^|[^0-9])8\.[0-9]+' \
    && LD_BIND_NOW=1 /opt/zymyr/sim/container/system-exec.sh \
       /usr/libexec/gz/transport13/gz-transport-service --version \
    && gz service --help > /opt/zymyr/build-manifest/gz-service-help.txt
RUN PYTHONPATH=/opt/zymyr/sdk/python python3 /opt/zymyr/tools/generate_world.py --source /opt/px4/Tools/simulation/gz \
    --output /opt/zymyr/sim/worlds --map /opt/zymyr/config/markers.json
# Fail the build, not the flight, if the SITL hover calibration cannot be derived.
RUN mkdir -p /opt/zymyr/build-manifest && python3 /opt/zymyr/tools/sitl_hover_thrust.py \
    --models /opt/px4/Tools/simulation/gz/models --model x500_flow \
    --airframe /opt/px4/build/px4_sitl_default/etc/init.d-posix/airframes/4001_gz_x500 \
    --world /opt/zymyr/sim/worlds/cage.sdf --report /opt/zymyr/build-manifest/sitl-hover-thrust.json
RUN chmod +x /opt/zymyr/sim/container/entrypoint.sh
WORKDIR /opt/zymyr
ENTRYPOINT ["/usr/bin/tini", "--", "/opt/zymyr/sim/container/entrypoint.sh"]
CMD ["python3", "-m", "examples.takeoff_land"]
