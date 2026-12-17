set -eo pipefail
source ros/install/local_setup.bash
source candidate/install/local_setup.bash
d=/repo/experiments/rmw-agnocast/audit-pilot2/portable
python3 "$d/prepare.py"
colcon --log-base portable/log build --paths portable/probe --build-base portable/build --install-base portable/install --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
grep '/portable/probe/include/rclcpp/loaned_message.hpp' portable/build/payload_matrix/CMakeFiles/ros_path.dir/sample.cpp.o.d
if ldd portable/install/payload_matrix/bin/ros_path | grep -i agnocast; then exit 1; fi
