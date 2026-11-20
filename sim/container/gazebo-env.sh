# Source after ROS setup: the ROS vendor CLI must also discover system Harmonic.
# Preserve ROS command paths for the bridge and add the OSRF Debian configs.
export GZ_CONFIG_PATH="/usr/share/gz${GZ_CONFIG_PATH:+:$GZ_CONFIG_PATH}"
