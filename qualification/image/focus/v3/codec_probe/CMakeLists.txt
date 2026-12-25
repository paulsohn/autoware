cmake_minimum_required(VERSION 3.16)
project(codec_probe)
find_package(ament_cmake REQUIRED)
foreach(pkg IN ITEMS rclcpp codec_msgs agnocast_buffer agnocast_transport rosidl_typesupport_introspection_cpp)
  find_package(${pkg} REQUIRED)
endforeach()
add_executable(probe probe.cpp)
target_compile_features(probe PRIVATE cxx_std_17)
target_include_directories(probe PRIVATE ../rmw_agnocast/src)
target_link_libraries(probe rclcpp::rclcpp codec_msgs::codec_msgs__rosidl_typesupport_cpp
  agnocast_buffer::agnocast_buffer agnocast_transport::agnocast_transport
  rosidl_typesupport_introspection_cpp::rosidl_typesupport_introspection_cpp)
install(TARGETS probe DESTINATION lib/codec_probe)
ament_package()
