#!/usr/bin/env bash
set -e
source build/migration-guide/install/local_setup.bash
source build/standalone/o3-install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp XML_CATALOG_FILES=/ws/build/agnocast-lyrical/catalog.xml
source build/standalone/release-cie/install/local_setup.bash
v=build/early/generic/life-19183e3
source build/early/generic/life-19183e3/testinstall/agnocast_buffer/share/agnocast_buffer/local_setup.bash
export MAKEFLAGS=-j1 CMAKE_BUILD_PARALLEL_LEVEL=1
colcon --log-base "$v/log" build --executor sequential --paths "$v/cleanup" --build-base "$v/cleanupobj" --install-base "$v/cleanupinstall" --cmake-args -Dagnocastlib_DIR=/ws/build/early/generic/life-19183e3/testinstall/agnocastlib/share/agnocastlib/cmake -Dagnocast_buffer_DIR=/ws/build/early/generic/life-19183e3/testinstall/agnocast_buffer/share/agnocast_buffer/cmake -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_POLICY_VERSION_MINIMUM=3.5
