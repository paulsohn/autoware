cmake_minimum_required(VERSION 3.18)
project(release_ros)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
add_executable(release_ros_check check.cpp)
target_link_libraries(release_ros_check PRIVATE rclcpp::rclcpp
  std_msgs::std_msgs__rosidl_typesupport_cpp ${CMAKE_DL_LIBS})
install(TARGETS release_ros_check DESTINATION bin)
