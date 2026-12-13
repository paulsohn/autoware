cmake_minimum_required(VERSION 3.16)
project(rmw_agnocast)
find_package(ament_cmake REQUIRED)
find_package(agnocastlib REQUIRED)
find_package(ament_index_cpp REQUIRED)
find_package(fastcdr REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rcpputils REQUIRED)
find_package(rcutils REQUIRED)
find_package(rmw REQUIRED)
find_package(rosidl_buffer REQUIRED)
find_package(rosidl_runtime_c REQUIRED)
find_package(rosidl_typesupport_fastrtps_cpp REQUIRED)
find_package(rosidl_typesupport_introspection_cpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)

add_library(${PROJECT_NAME} SHARED rmw.cpp c_cloud.cpp endpoints.cpp reader.cpp transport.cpp context.cpp gateway_start.cpp filter.cpp events.cpp graph.cpp services.cpp serialization.cpp unsupported.cpp)
# Some ROS targets export every generated typesupport library. Only retain
# direct dependencies that resolve symbols in this shared object.
target_link_options(${PROJECT_NAME} PRIVATE "LINKER:--as-needed")
target_link_libraries(${PROJECT_NAME} PRIVATE
  agnocastlib::agnocast
  ament_index_cpp::ament_index_cpp
  fastcdr
  rclcpp::rclcpp
  rcpputils::rcpputils
  rcutils::rcutils
  rmw::rmw
  rosidl_buffer::rosidl_buffer
  rosidl_runtime_c::rosidl_runtime_c
  rosidl_typesupport_fastrtps_cpp::rosidl_typesupport_fastrtps_cpp
  rosidl_typesupport_introspection_cpp::rosidl_typesupport_introspection_cpp
  sensor_msgs::sensor_msgs__rosidl_generator_c
  sensor_msgs::sensor_msgs__rosidl_generator_cpp
  std_msgs::std_msgs__rosidl_typesupport_cpp)
register_rmw_implementation("cpp:rosidl_typesupport_introspection_cpp")
install(TARGETS ${PROJECT_NAME} DESTINATION lib)
install(FILES host_cloud_view.hpp DESTINATION include/rmw_agnocast)
ament_export_include_directories(include)
ament_export_dependencies(rosidl_buffer)
if(BUILD_TESTING)
  enable_testing()
  add_subdirectory(test)
endif()
ament_package()
