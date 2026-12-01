cmake_minimum_required(VERSION 3.24)
project(autoware_carla_map_asset NONE)

find_package(ament_cmake REQUIRED)

set(map_source "https://raw.githubusercontent.com/carla-simulator/carla/3ea166118d2c3c094b13b15c5b7a66a9a279998d/PythonAPI/examples/av_stacks/autoware/map_tools/maps/Town10HD")
file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/data")

function(fetch_map_file name checksum)
  file(DOWNLOAD "${map_source}/${name}" "${CMAKE_CURRENT_BINARY_DIR}/data/${name}"
    EXPECTED_HASH "SHA256=${checksum}" TLS_VERIFY ON)
  install(FILES "${CMAKE_CURRENT_BINARY_DIR}/data/${name}" DESTINATION share/${PROJECT_NAME})
endfunction()

fetch_map_file(lanelet2_map.osm ed06dba0dc480504300e1afbefbddec44fc9e38fef75416fc5d0957971ccd052)
fetch_map_file(pointcloud_map.pcd e00f40ae2a6b3f1e3277cba6c8a1d4428452daff84aab2929b08220b118b2f01)
fetch_map_file(map_projector_info.yaml 84c7f9f0acd71778fe6cd541bebb28fcba108a4e3ba0937edae323ba451f8697)
install(FILES LICENSE DESTINATION share/${PROJECT_NAME})

ament_package()
