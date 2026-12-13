cmake_minimum_required(VERSION 3.14)
project(autoware_radar_objects_adapter)

find_package(autoware_cmake REQUIRED)
autoware_package()

ament_auto_add_library(${PROJECT_NAME} SHARED
  src/radar_objects_adapter.cpp
  src/radar_objects_adapter_node.cpp
)

rclcpp_components_register_nodes(${PROJECT_NAME} "autoware::radar_objects_adapter::RadarObjectsAdapterNode")
ament_auto_add_executable(radar_objects_adapter_node src/radar_objects_adapter_main.cpp)

if(BUILD_TESTING)
  find_package(ament_cmake_ros REQUIRED)

  # Unit test of the rclcpp-free logic. It calls RadarObjectsAdapter directly and needs no ROS
  # context, so it is a plain gtest and runs whether or not agnocast is enabled.
  ament_add_gtest(test_radar_objects_adapter
    test/test_radar_objects_adapter.cpp
  )
  target_include_directories(test_radar_objects_adapter PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
  target_link_libraries(test_radar_objects_adapter ${PROJECT_NAME})

  # Integration test of the node over its real topics; the conversion is covered by the unit
  # test above. Runs in an isolated ROS domain so that it cannot interfere with other tests.
  ament_add_ros_isolated_gtest(test_radar_objects_adapter_node
    test/test_radar_objects_adapter_node.cpp
    TIMEOUT 120
  )
  target_include_directories(test_radar_objects_adapter_node PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/src
  )
  target_link_libraries(test_radar_objects_adapter_node
    ${PROJECT_NAME}
  )
  ament_target_dependencies(test_radar_objects_adapter_node
    autoware_perception_msgs
    autoware_sensing_msgs
    rclcpp
  )
endif()

ament_auto_package(INSTALL_TO_SHARE launch config)
