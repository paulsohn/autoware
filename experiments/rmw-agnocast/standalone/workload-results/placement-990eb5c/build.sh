set -eu
source build/early/generic/full-990eb5c/host.sh
x=$g/placement-990eb5c
chmod g+w "$x"
mkdir -p "$x/road"
chmod g+w "$x/road"
cp "$g/road-wake-990eb5c/"{full,base}.so "$x/"
python3 "$x/prepare.py"
bash "$f/build-runtime.sh" --stripped bash -ec '
source build/standalone/release-path/install/local_setup.bash
source build/perception-replay/install/local_setup.bash
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
cd build/early/generic/placement-990eb5c
colcon build --paths universe_detection_replay --executor sequential --cmake-target cluster --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
'
