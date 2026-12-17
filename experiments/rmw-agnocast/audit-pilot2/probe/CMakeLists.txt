cmake_minimum_required(VERSION 3.16)
project(pilot_audit)
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(agnocast_buffer REQUIRED)
add_executable(ownership ownership.cpp)
target_link_libraries(ownership rclcpp::rclcpp ${agnocast_buffer_TARGETS} ${std_msgs_TARGETS} ${sensor_msgs_TARGETS})
install(TARGETS ownership DESTINATION lib/${PROJECT_NAME})
ament_package()

# Compile the pinned pilot's admission failure controls without changing its install.
find_package(agnocastlib REQUIRED)
find_package(rosidl_typesupport_introspection_cpp REQUIRED)
set(pilot "$ENV{AUDIT_SOURCE}")
add_executable(reader_failure ${pilot}/test/reader_failure_check.cpp)
target_include_directories(reader_failure PRIVATE ${pilot}/src)
target_link_libraries(reader_failure PRIVATE rclcpp::rclcpp std_msgs::std_msgs__rosidl_typesupport_cpp
  agnocastlib::agnocast rosidl_typesupport_introspection_cpp::rosidl_typesupport_introspection_cpp)
install(TARGETS reader_failure DESTINATION lib/${PROJECT_NAME})

add_executable(scope scope.cpp)
target_link_libraries(scope PRIVATE rclcpp::rclcpp agnocastlib::agnocast std_msgs::std_msgs__rosidl_typesupport_cpp)
install(TARGETS scope DESTINATION lib/${PROJECT_NAME})

add_executable(lifetime lifetime.cpp)
target_link_libraries(lifetime PRIVATE rclcpp::rclcpp std_msgs::std_msgs__rosidl_typesupport_cpp)
install(TARGETS lifetime DESTINATION lib/${PROJECT_NAME})

add_executable(retirement retirement.cpp)
target_include_directories(retirement PRIVATE ${pilot}/src)
target_link_libraries(retirement PRIVATE rclcpp::rclcpp std_msgs::std_msgs__rosidl_typesupport_cpp
  agnocastlib::agnocast rosidl_typesupport_introspection_cpp::rosidl_typesupport_introspection_cpp)
install(TARGETS retirement DESTINATION lib/${PROJECT_NAME})

add_executable(recovery recovery.cpp)
target_link_libraries(recovery PRIVATE rclcpp::rclcpp agnocastlib::agnocast
  ${std_msgs_TARGETS} ${sensor_msgs_TARGETS} ${CMAKE_DL_LIBS})
install(TARGETS recovery DESTINATION lib/${PROJECT_NAME})
