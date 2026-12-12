#!/usr/bin/env bash
# Build the complete IPC-facing road overlay without sourcing a native install.
set -e
export ENABLE_AGNOCAST=0 AGNOCAST_RMW_ONLY=1
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
source build/standalone/release-path/install/local_setup.bash
source build/standalone/release-cie/install/local_setup.bash
dest=build/ipc-stage/ros
if [[ ${1:-} != resume && -e "$dest" ]]; then
  echo "Use a fresh $dest or pass resume for an existing ROS-only build." >&2
  exit 2
fi
# The runner sources the ROS-only base workspace for message and buffer packages.
if ros2 pkg prefix agnocastlib 2>/dev/null; then
  echo "Unexpected Agnocast underlay" >&2
  exit 2
fi
build_packages() {
  colcon --log-base "$dest/log" build --build-base "$dest/obj" --install-base "$dest/install" \
    --executor sequential --paths "$@" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
    '-DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -Wno-error=unknown-warning-option' \
    -DRMW_IMPLEMENTATION=rmw_zenoh_cpp "${options[@]}"
  source "$dest/install/local_setup.bash"
}
options=()
build_packages src/core/agnocast/src/agnocastlib src/rmw_agnocast \
  src/core/autoware_core/common/autoware_agnocast_wrapper \
  src/universe/external/managed_transform_buffer/managed_transform_buffer \
  build/agnocast-lyrical/point_cloud_msg_wrapper src/core/autoware_msgs/autoware_sensing_msgs
options=(-DUNIVERSE_BUFFER_MATRIX=ON)
build_packages src/universe_crop_benchmark
options=(-DSYNC_STANDALONE_CIE=ON -DSYNC_NATIVE=OFF)
build_packages src/universe_sync_benchmark
python3 "$(dirname "$0")/../road/build-edge.py" "$dest"
if grep -EH '/(agnocast-lyrical|migration-guide|universe-pipeline-native)/install/|USE_AGNOCAST_ENABLED' \
    "$dest"/obj/*/CMakeCache.txt "$dest"/obj/*/CMakeFiles/*.dir/{flags.make,link.txt}; then
  echo "Native build inputs found" >&2
  exit 1
fi
