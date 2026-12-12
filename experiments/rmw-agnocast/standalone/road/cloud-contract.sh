#!/usr/bin/env bash
set -e
source build/agnocast-lyrical/install/local_setup.bash
source build/migration-guide/install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/road/c-cloud/install/local_setup.bash
dest=/ws/build/road/c-cloud
case $1 in
  build)
    flags=$dest/obj/rmw_agnocast/CMakeFiles/rmw_agnocast.dir/flags.make
    clang++-21 $(sed -n 's/^CXX_\(FLAGS\|INCLUDES\) = //p' "$flags") -Iinstall/cuda_buffer/include/cuda_buffer -I/usr/local/cuda-13.0/include -Isrc/rmw_agnocast -UNDEBUG -Wl,--export-dynamic \
      "$(dirname "$0")/cloud-contract.cpp" -o "$dest/contract" \
      -L"$dest/install/rmw_agnocast/lib" -L"$dest/install/agnocastlib/lib" -L/opt/ros/lyrical/lib \
      -lrmw_agnocast -lagnocast -lrmw -lrcutils -lsensor_msgs__rosidl_typesupport_c \
      -lsensor_msgs__rosidl_generator_c -lrosidl_runtime_c -lrosidl_buffer -lsensor_msgs__rosidl_typesupport_cpp -Linstall/cuda_buffer/lib -lcuda_buffer -L/usr/local/cuda-13.0/lib64 -lcudart -ldl
    exit ;;
  baseline) export LD_LIBRARY_PATH="/ws/build/dispatch/pending/baseline:$LD_LIBRARY_PATH"; test "$2" = bench ;;
  candidate) ;;
  *) exit 2 ;;
esac
shift
export RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
exec "$dest/contract" "$@"
