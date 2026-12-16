set -eu
source build/early/generic/full-990eb5c/host.sh
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
export CMAKE_BUILD_PARALLEL_LEVEL=1 MAKEFLAGS=-j1
cd /ws/build/early/generic/recovery-19183e3
colcon build --paths rmw_agnocast --executor sequential --build-base ubobj --install-base ubinstall --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF "-DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -fsanitize=undefined -fno-sanitize-recover=undefined -fno-omit-frame-pointer -fno-sanitize-link-runtime" -DCMAKE_SHARED_LINKER_FLAGS=-lubsan
'
