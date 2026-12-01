cmake_minimum_required(VERSION 3.24)
project(autoware_replay_map_asset NONE)

find_package(ament_cmake REQUIRED)
include(FetchContent)

FetchContent_Declare(
  map_data
  URL https://autoware-files.s3.us-west-2.amazonaws.com/maps/demos/sample-map-rosbag.zip
  URL_HASH SHA256=07e2da0b0bf12e2324f7083c2ce5556fb8044c50cef1da6428ab9084c3903bc8
  DOWNLOAD_EXTRACT_TIMESTAMP FALSE
)
FetchContent_MakeAvailable(map_data)

install(
  FILES
    "${map_data_SOURCE_DIR}/lanelet2_map.osm"
    "${map_data_SOURCE_DIR}/pointcloud_map.pcd"
    "${map_data_SOURCE_DIR}/map_projector_info.yaml"
  DESTINATION share/${PROJECT_NAME}
)
ament_package()
