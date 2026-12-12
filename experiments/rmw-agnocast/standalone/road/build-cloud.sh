#!/usr/bin/env bash
set -e
source build/agnocast-lyrical/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
dest=build/road/c-cloud
if [[ $1 == rmw_agnocast ]]; then source "$dest/install/local_setup.bash"; fi
colcon --log-base "$dest/log" build --build-base "$dest/obj" --install-base "$dest/install" \
  --paths src/core/agnocast/src/agnocastlib src/rmw_agnocast --packages-select "$@" --executor sequential \
  --cmake-force-configure --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DRMW_IMPLEMENTATION=rmw_zenoh_cpp \
  -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
