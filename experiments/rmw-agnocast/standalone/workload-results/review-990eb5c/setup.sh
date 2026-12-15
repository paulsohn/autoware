set -eu
source build/early/generic/full-990eb5c/host.sh
r=$g/review-990eb5c
h=$g/qualify-990eb5c
chmod g+w "$r"
cp -r "$h/rmw_agnocast" "$r/"
cp "$h/"{base,candidate}.so "$r/"
cp "$r/limits.cpp" "$r/rmw_agnocast/"
cat >> "$r/rmw_agnocast/CMakeLists.txt" <<'CMAKE'
add_executable(limits limits.cpp)
target_link_libraries(limits PRIVATE rclcpp::rclcpp std_msgs::std_msgs__rosidl_typesupport_cpp)
CMAKE
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_zenoh_cpp
cd build/early/generic/review-990eb5c
colcon build --paths rmw_agnocast --executor sequential --cmake-target limits --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,defs
for v in base candidate;do
 mkdir /tmp/$v
 cp "$v.so" /tmp/$v/librmw_agnocast.so
 echo "$v"
 timeout 10 env LD_PRELOAD="$AGNOCAST_HOOK" RMW_IMPLEMENTATION=rmw_agnocast LD_LIBRARY_PATH=/tmp/$v:$LD_LIBRARY_PATH build/rmw_agnocast/limits
done
'
