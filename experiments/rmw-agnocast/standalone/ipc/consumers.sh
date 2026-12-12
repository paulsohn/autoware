#!/usr/bin/env bash
# Reconfigure both wrapper consumers to remove the native CIE link interface.
set -e
export ENABLE_AGNOCAST=0 AGNOCAST_RMW_ONLY=1
source build/perception-replay/install/local_setup.bash
source build/tracker-replay/install/local_setup.bash
source build/road/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
dest=build/ipc-stage/ros
source "$dest/install/local_setup.bash"
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
colcon --log-base "$dest/log" build --executor sequential --build-base "$dest/obj" --install-base "$dest/install" \
  --paths src/core/autoware_core/localization/autoware_gyro_odometer build/tracker-replay/src/autoware_multi_object_tracker \
  --cmake-args -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  '-DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -Wno-error=unknown-warning-option'
for pkg in autoware_gyro_odometer autoware_multi_object_tracker; do
  grep -F "autoware_agnocast_wrapper_DIR:PATH=/ws/$dest/install/autoware_agnocast_wrapper/" "$dest/obj/$pkg/CMakeCache.txt"
  if readelf -d "$dest/install/$pkg"/lib/*.so | grep 'NEEDED.*libagnocast'; then exit 1; fi
done
