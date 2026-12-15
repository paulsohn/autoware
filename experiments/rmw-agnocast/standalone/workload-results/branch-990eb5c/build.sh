set -eu
source build/early/generic/full-990eb5c/host.sh
d=build/early/generic/branch-990eb5c
for variant in ros native; do
 opts=()
 if [[ $variant == ros ]];then opts=(--stripped);fi
 bash "$f/build-runtime.sh" "${opts[@]}" bash -ec '
 if [[ $1 == ros ]];then
  source build/early/a2/environment.sh
  source build/early/generic/select-wait/testinstall/local_setup.bash
  extra=(-DRMW_IMPLEMENTATION=rmw_zenoh_cpp -DUNIVERSE_BUFFER_MATRIX=ON)
 else
  export ENABLE_AGNOCAST=1
  source build/agnocast-lyrical/install/local_setup.bash
  source build/universe-pipeline-native/install/local_setup.bash
  source build/standalone/release-path/install/local_setup.bash
  extra=(-DRMW_IMPLEMENTATION=rmw_cyclonedds_cpp -DUNIVERSE_BUFFER_MATRIX=OFF)
 fi
 export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 CUDAToolkit_ROOT=/usr/local/cuda-13.0
 cd build/early/generic/branch-990eb5c/$1
 colcon build --paths src --executor sequential --cmake-args -DCMAKE_BUILD_TYPE=Release "-DCMAKE_CXX_FLAGS_RELEASE=-O3 -DNDEBUG" -DBUILD_TESTING=OFF "-DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -Wno-error=unknown-warning-option" "${extra[@]}"
 ' bash "$variant"
done
