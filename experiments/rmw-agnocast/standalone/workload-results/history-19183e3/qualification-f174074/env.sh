root=/ws/build/early/generic
common=$root/rcl-cache/standalone/install
source "$common/local_setup.bash"
prefix=$common
if [[ $BENCH_VARIANT == candidate ]]; then
 prefix=$root/life-19183e3/testinstall
 source "$prefix/local_setup.bash"
fi
export LD_LIBRARY_PATH="$prefix/rmw_agnocast/lib:$prefix/agnocastlib/lib:$prefix/agnocast_buffer/lib:$common/rcl/lib:$common/rclcpp/lib:$LD_LIBRARY_PATH"
export RMW_IMPLEMENTATION=rmw_agnocast ROAD_C_CLOUD=1 ROAD_PREFIX="$prefix" BENCH_EXPECTED_LIB="$prefix/agnocastlib/lib/libagnocast.so" PATH_BENCH_EXPECT_RMW="$prefix/rmw_agnocast/lib/librmw_agnocast.so" AGNOCAST_HOOK=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
test "$(ros2 pkg prefix rmw_agnocast)" = "$prefix/rmw_agnocast"
ldd "$PATH_BENCH_EXPECT_RMW" |grep -F "$BENCH_EXPECTED_LIB"
