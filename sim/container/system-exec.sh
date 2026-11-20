#!/usr/bin/env bash
# OSRF/PX4 binaries are linked against system Gazebo, not ROS vendor copies.
# Scope this change to a child process so ROS nodes retain their own libraries.
set -eu
unset LD_LIBRARY_PATH
export GZ_CONFIG_PATH=/usr/share/gz
exec "$@"
