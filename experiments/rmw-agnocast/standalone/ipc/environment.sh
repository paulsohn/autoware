# Source the ROS dependencies first, then select the freshly linked wrapper consumers.
export ENABLE_AGNOCAST=0
source build/standalone/release-path/install/local_setup.bash
source build/standalone/release-cie/install/local_setup.bash
source build/perception-replay/install/local_setup.bash
source build/tracker-replay/install/local_setup.bash
source build/road/install/local_setup.bash
source build/ipc-stage/ros/install/local_setup.bash
export IPC_ROOT=/ws/build/ipc-stage/ros
export RMW_IMPLEMENTATION=rmw_agnocast
for package in agnocastlib rmw_agnocast managed_transform_buffer autoware_agnocast_wrapper universe_crop_benchmark universe_sync_benchmark autoware_gyro_odometer autoware_multi_object_tracker; do
  test "$(ros2 pkg prefix "$package")" = "$IPC_ROOT/install/$package"
done
if ros2 pkg prefix agnocast_cie_thread_configurator 2>/dev/null; then
  echo "Unexpected bundled CIE package" >&2
  exit 1
fi
export LD_LIBRARY_PATH="$IPC_ROOT/install/universe_sync_benchmark/lib:/ws/build/perception-replay/install/universe_detection_replay/lib:$LD_LIBRARY_PATH"
export TRACKER_PREFIX="$IPC_ROOT/install/autoware_multi_object_tracker"
export GYRO_PREFIX="$IPC_ROOT/install"
export SYNC_CROP_COMPONENT_PREFIX="$IPC_ROOT/install/universe_crop_benchmark"
export SYNC_CIE_EXECUTABLE="$IPC_ROOT/obj/universe_sync_benchmark/sync_standalone_cie"
