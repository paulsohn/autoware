# The RMW supplies graph, service and scheduling semantics. Only compile the
# process lifecycle, publisher loans and eventfd-backed subscriber transport.
find_package(tracetools REQUIRED)
find_package(LTTngUST REQUIRED)
find_package(rcpputils REQUIRED)
find_package(rmw REQUIRED)
find_package(rosidl_typesupport_introspection_cpp REQUIRED)

add_library(agnocast SHARED
  src/agnocast.cpp src/agnocast_utils.cpp src/agnocast_smart_pointer.cpp
  src/agnocast_publisher.cpp src/agnocast_subscription.cpp src/agnocast_tracepoint_wrapper.c)
target_compile_definitions(agnocast PRIVATE AGNOCAST_RMW_ONLY)
target_link_options(agnocast PRIVATE -Wl,-z,defs)
target_include_directories(agnocast PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
  ${tracetools_INCLUDE_DIRS} ${LTTNGUST_INCLUDE_DIRS})
target_link_libraries(agnocast PUBLIC rclcpp::rclcpp rmw::rmw rcpputils::rcpputils
  ${rosidl_typesupport_introspection_cpp_TARGETS} ${tracetools_LIBRARIES} ${LTTNGUST_LIBRARIES})

install(TARGETS agnocast EXPORT export_agnocastlib LIBRARY DESTINATION lib)
foreach(header IN ITEMS callback_info epoll epoll_event epoll_update_dispatcher init ioctl
    public_api publisher smart_pointer subscription utils)
  install(FILES include/agnocast/agnocast_${header}.hpp DESTINATION include/agnocast)
endforeach()
install(FILES include/agnocast/agnocast_tracepoint_wrapper.h DESTINATION include/agnocast)
ament_export_targets(export_agnocastlib HAS_LIBRARY_TARGET)
ament_export_dependencies(rclcpp rmw rcpputils rosidl_typesupport_introspection_cpp tracetools)
