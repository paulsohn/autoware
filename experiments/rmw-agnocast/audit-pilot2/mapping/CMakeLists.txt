cmake_minimum_required(VERSION 3.18)
project(mapping_audit)
find_package(agnocastlib REQUIRED)
add_executable(mapping_check check.cpp)
target_link_libraries(mapping_check PRIVATE agnocastlib::agnocast)
install(TARGETS mapping_check DESTINATION bin)

find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
add_executable(rmw_mapping_check rmw_check.cpp)
target_link_libraries(rmw_mapping_check PRIVATE rclcpp::rclcpp
  agnocastlib::agnocast std_msgs::std_msgs__rosidl_typesupport_cpp)
install(TARGETS rmw_mapping_check DESTINATION bin)
