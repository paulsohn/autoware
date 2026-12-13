cmake_minimum_required(VERSION 3.18)
project(agnocastlib)

find_package(ament_cmake REQUIRED)
find_package(rcutils REQUIRED)
find_package(rmw REQUIRED)
find_library(LTTNG_UST lttng-ust REQUIRED)
ament_package_xml()
set(PACKAGE_VERSION "${agnocastlib_VERSION}")
configure_file(include/agnocast/agnocast_version.hpp.in agnocast_version.hpp)

add_library(agnocast SHARED
  src/agnocast.cpp
  src/agnocast_publisher.cpp
  src/agnocast_smart_pointer.cpp
  src/agnocast_subscription.cpp
  src/agnocast_utils.cpp)
target_compile_features(agnocast PUBLIC cxx_std_17)
target_include_directories(agnocast
  PRIVATE "${CMAKE_CURRENT_BINARY_DIR}"
  PUBLIC "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>" "$<INSTALL_INTERFACE:include>")
target_link_libraries(agnocast PUBLIC rcutils::rcutils rmw::rmw PRIVATE ${LTTNG_UST})

if(BUILD_TESTING)
  enable_testing()
  add_executable(test_ipc test/ipc.cpp)
  target_link_libraries(test_ipc PRIVATE agnocast)
  add_test(NAME ipc COMMAND test_ipc)
  set_tests_properties(ipc PROPERTIES SKIP_RETURN_CODE 77 TIMEOUT 15)
endif()

install(TARGETS agnocast EXPORT export_agnocastlib LIBRARY DESTINATION lib)
install(DIRECTORY include/ DESTINATION include FILES_MATCHING PATTERN "*.hpp")
ament_export_dependencies(rcutils rmw)
ament_export_targets(export_agnocastlib HAS_LIBRARY_TARGET)
ament_package()
