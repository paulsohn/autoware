set -eu
source build/early/generic/full-990eb5c/host.sh
h=$g/qualify-990eb5c
bash "$f/build-runtime.sh" --stripped bash -ec '
source build/standalone/release-path/install/local_setup.bash
source build/early/generic/select-wait/testinstall/local_setup.bash
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
cd build/early/generic/qualify-990eb5c
colcon build --paths rmw_agnocast --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,defs
'
cp "$h/install/rmw_agnocast/lib/librmw_agnocast.so" "$h/$1.so"
