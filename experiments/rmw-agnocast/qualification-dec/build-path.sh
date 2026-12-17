set -eu
o=build/composition/dec
u=../autoware-buffer-clean/build/early/generic/dec18
mkdir -p "$o/pathsrc"
cp "$u/../stage-e/regression/path.cpp" "$o/pathsrc"
cp ../autoware-buffer-clean/src/agnocast_rmw_loan_probe/{fixed_scope.hpp,cie_benchmark_qos.cpp} "$o/pathsrc"
cat > "$o/pathsrc/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.16)
project(path_probe)
foreach(pkg IN ITEMS ament_cmake nav_msgs rclcpp rmw callback_isolated_executor)
  find_package(${pkg} REQUIRED)
endforeach()
add_executable(path path.cpp cie_benchmark_qos.cpp)
target_compile_definitions(path PRIVATE PATH_BENCH_CIE)
target_link_libraries(path ${nav_msgs_TARGETS} rclcpp::rclcpp rmw::rmw callback_isolated_executor::callback_isolated_executor)
target_link_options(path PRIVATE -Wl,--export-dynamic-symbol=rcl_publisher_init)
install(TARGETS path DESTINATION bin)
CMAKE
bash "$o/wrapper" shell bash -ec '
 source ros/install/local_setup.bash
 source candidate/install/local_setup.bash
 colcon build --paths dec/pathsrc --executor sequential --build-base dec/pathbuild --install-base dec/pathinstall --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
'
cp "$o/pathinstall/path_probe/bin/path" "$u"
