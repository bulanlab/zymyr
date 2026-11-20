# Source after ROS setup. Every gz subprocess, including PX4 and LED requests,
# uses a system-library child environment; the calling ROS environment is intact.
zymyr_container_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PATH="$zymyr_container_dir/bin:$PATH"
unset zymyr_container_dir
