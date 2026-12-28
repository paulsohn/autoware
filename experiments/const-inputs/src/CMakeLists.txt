cmake_minimum_required(VERSION 3.20)
project(aw_const C CXX)
set(CMAKE_CXX_STANDARD 20)
enable_testing()
find_package(GTest REQUIRED)
foreach(pkg rclcpp rclcpp_components tf2_ros autoware_perception_msgs diagnostic_msgs nav_msgs ament_index_cpp)
  find_package(${pkg} REQUIRED)
endforeach()
set(utils /aw/core/autoware_utils)
set(conv /aw/core/autoware_core/perception/autoware_perception_objects_converter)
set(kin /aw/universe/autoware_universe/evaluator/autoware_kinematic_evaluator)
add_library(nodes SHARED ${conv}/src/detected_to_predicted_objects_converter.cpp
  ${kin}/src/kinematic_evaluator_node.cpp ${kin}/src/metrics_calculator.cpp
  ${kin}/src/metrics/kinematic_metrics.cpp)
target_include_directories(nodes PUBLIC ${conv}/src ${kin}/include ${utils}/autoware_utils/include
  ${utils}/autoware_utils_math/include ${utils}/autoware_utils_uuid/include)
target_link_libraries(nodes PUBLIC rclcpp::rclcpp rclcpp_components::component tf2_ros::tf2_ros
  ${autoware_perception_msgs_TARGETS} ${nav_msgs_TARGETS} ${diagnostic_msgs_TARGETS} ament_index_cpp::ament_index_cpp)
add_executable(conversion ${conv}/test/test_conversion.cpp)
target_link_libraries(conversion nodes GTest::gtest)
add_executable(velocity ${kin}/test/test_kinematic_evaluator_node.cpp)
target_link_libraries(velocity nodes GTest::gtest_main)
foreach(test conversion velocity)
  add_test(NAME ${test} COMMAND ${test})
endforeach()
file(MAKE_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}/share/ament_index/resource_index/packages)
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/share/ament_index/resource_index/packages/autoware_kinematic_evaluator "")
file(COPY ${kin}/param DESTINATION ${CMAKE_CURRENT_BINARY_DIR}/share/autoware_kinematic_evaluator)
if(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/pipeline.cpp)
  add_executable(pipeline pipeline.cpp)
  target_link_libraries(pipeline nodes)
endif()

if(BUILD_CLOUD)
  set(obs /aw/universe/autoware_universe/control/autoware_obstacle_collision_checker)
  set(vehicle /aw/core/autoware_core/common/autoware_vehicle_info_utils)
  foreach(pkg diagnostic_updater autoware_internal_debug_msgs autoware_internal_planning_msgs autoware_planning_msgs pcl_ros tf2_eigen tf2_geometry_msgs visualization_msgs)
    find_package(${pkg} REQUIRED)
  endforeach()
  file(GLOB inc ${utils}/*/include)
  add_library(collision SHARED ${obs}/src/obstacle_collision_checker_node.cpp
    ${utils}/autoware_utils_visualization/src/marker_helper.cpp
    ${obs}/src/obstacle_collision_checker.cpp ${obs}/src/debug.cpp
    ${vehicle}/src/vehicle_info.cpp ${vehicle}/src/vehicle_info_utils.cpp
    ${utils}/autoware_utils_geometry/src/geometry/geometry.cpp
    ${utils}/autoware_utils_geometry/src/geometry/gjk_2d.cpp)
  target_include_directories(collision PUBLIC ${inc} ${obs}/include ${vehicle}/include /usr/include/eigen3 /usr/include/pcl-1.15)
  target_link_libraries(collision PUBLIC rclcpp::rclcpp rclcpp_components::component tf2_ros::tf2_ros diagnostic_updater::diagnostic_updater
    ${autoware_planning_msgs_TARGETS} ${autoware_internal_debug_msgs_TARGETS} ${autoware_internal_planning_msgs_TARGETS}
    ${nav_msgs_TARGETS} ${visualization_msgs_TARGETS} pcl_ros::pcl_ros_tf tf2_geometry_msgs::tf2_geometry_msgs tf2_eigen::tf2_eigen)
  if(EXISTS ${CMAKE_CURRENT_SOURCE_DIR}/cloud.cpp)
    add_executable(cloud cloud.cpp)
    target_link_libraries(cloud collision)
  endif()
endif()
