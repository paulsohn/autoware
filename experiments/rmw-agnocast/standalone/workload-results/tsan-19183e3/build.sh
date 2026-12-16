set -eu
source build/early/generic/full-990eb5c/host.sh
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
export CC=/usr/bin/gcc-15 CXX=/usr/bin/g++-15 RMW_IMPLEMENTATION=rmw_zenoh_cpp
export CMAKE_BUILD_PARALLEL_LEVEL=1 MAKEFLAGS=-j1
cd /ws/build/early/generic/tsan-19183e3
colcon build --paths rmw_agnocast --executor sequential --build-base obj --install-base install --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF "-DCMAKE_CXX_FLAGS=-fsanitize=thread -fno-omit-frame-pointer -g1"
'
