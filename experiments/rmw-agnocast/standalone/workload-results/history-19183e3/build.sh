set -e
source build/standalone/release-path/install/local_setup.bash
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
d=build/early/generic/life-19183e3
colcon --log-base "$d/log" build --paths "$d/agnocast_buffer" "$d/agnocastlib" "$d/rmw_agnocast" --executor sequential --event-handlers console_cohesion- --build-base "$d/testobj" --install-base "$d/testinstall" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,defs
