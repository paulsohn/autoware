set -eo pipefail
f=build/early/generic/compose18
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root) BUFFER_BENCHMARK_ENGINE=docker
for arm in "$@"; do
 bash build/early/runtime.sh bash -ec '
  f=build/early/generic/compose18
  source build/agnocast-lyrical/install/local_setup.bash
  source build/standalone/o3-install/local_setup.bash
  source build/standalone/release-path/install/local_setup.bash
  source build/standalone/release-cie/install/local_setup.bash
  native=OFF
  if [[ $1 == native ]];then native=ON;export ENABLE_AGNOCAST=1;fi
  if [[ $1 == candidate ]];then source build/early/generic/dec18/install/local_setup.bash;fi
  export CC=clang-21 CXX=clang++-21 CXXFLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
  colcon --log-base "$f/$1/log" build --paths "$f/src" --executor sequential --build-base "$f/$1/build" --install-base "$f/$1/install" --cmake-args -DCMAKE_BUILD_TYPE=Release -DNATIVE=$native -DCMAKE_POLICY_VERSION_MINIMUM=3.5
 ' bash "$arm"
done
