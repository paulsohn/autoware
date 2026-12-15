set -eu
source build/early/generic/full-990eb5c/host.sh
h=$g/qualify-990eb5c
cp "$h/registration.cpp" "$h/rmw_agnocast/"
if ! grep -q 'add_executable(registration' "$h/rmw_agnocast/CMakeLists.txt";then
 cat "$h/registration.cmake" >>"$h/rmw_agnocast/CMakeLists.txt"
fi
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
cd build/early/generic/qualify-990eb5c
colcon build --paths rmw_agnocast --executor sequential --cmake-target registration --cmake-force-configure --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
export RMW_IMPLEMENTATION=rmw_agnocast
for variant in guarded candidate;do
 mkdir /tmp/$variant
 args=()
 if [[ $variant == guarded ]];then
   cp ../race-990eb5c/guarded.so /tmp/$variant/librmw_agnocast.so
   args=(old)
 else
   cp candidate.so /tmp/$variant/librmw_agnocast.so
 fi
 echo "variant $variant"
 export PATH_BENCH_EXPECT_RMW=/tmp/$variant/librmw_agnocast.so
 timeout 45 env LD_LIBRARY_PATH=/tmp/$variant:$LD_LIBRARY_PATH LD_PRELOAD=$AGNOCAST_HOOK build/rmw_agnocast/registration "${args[@]}"
done
' bash
