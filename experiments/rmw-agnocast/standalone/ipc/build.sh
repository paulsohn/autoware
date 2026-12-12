#!/usr/bin/env bash
# Run inside the Lyrical build root, once per package in dependency order.
set -e
source build/agnocast-lyrical/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
dest=build/ipc-stage/$1
unset AGNOCAST_RMW_ONLY
case $1 in
  baseline|A) root=$dest ;;
  full) root=. ;;
  B) root=.; export AGNOCAST_RMW_ONLY=1 ;;
  *) exit 2 ;;
esac
if [[ $2 == rmw_agnocast ]]; then source "$dest/install/local_setup.bash"; fi
colcon --log-base "$dest/log" build --build-base "$dest/obj" --install-base "$dest/install" \
  --paths "$root/src/core/agnocast/src/agnocastlib" "$root/src/rmw_agnocast" \
  --packages-select "$2" --executor sequential --cmake-force-configure --cmake-clean-first \
  --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DRMW_IMPLEMENTATION=rmw_zenoh_cpp \
  -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
