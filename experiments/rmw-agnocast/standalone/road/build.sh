#!/usr/bin/env bash
set -e
source build/agnocast-lyrical/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/perception-replay/install/local_setup.bash
source build/tracker-replay/install/local_setup.bash
# Build only the staged RCR service interface needed by the logger.
sed -i '/find_package(example_interfaces/d; /include_directories(include)/,$d' build/road/logging_demo/CMakeLists.txt
sed -i '/^ament_package()/d' build/road/logging_demo/CMakeLists.txt
echo "ament_package()" >> build/road/logging_demo/CMakeLists.txt
export CXX=clang++-21 CC=clang-21
core=src/core/autoware_core
colcon --log-base build/road/log build --executor sequential --build-base build/road/obj --install-base build/road/install \
  --cmake-force-configure --paths build/road/logging_demo src/core/autoware_utils/autoware_utils_{diagnostics,logging,tf} "$core"/localization/autoware_{localization_util,gyro_odometer} \
  --cmake-args -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_POLICY_VERSION_MINIMUM=3.5
