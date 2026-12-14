
#include "cuda_blackboard/cuda_blackboard_async_publisher.hpp"

#include <cie_thread_configurator/cie_thread_configurator.hpp>
#include <rmw/rmw.h>

#include <cstring>

#include <functional>
#include <string>
#include <thread>
#include <utility>

namespace cuda_blackboard::detail
{

std::thread start_worker_thread(
  rclcpp::Node & node, const std::string & topic_name,
  std::function<void()> body)
{
  // The configurator matches the name exactly against its configuration, so it must be unique
  // among the threads it manages and the same in every run.
  if (std::strcmp(rmw_get_implementation_identifier(), "rmw_agnocast") == 0) {
    const std::string thread_name =
      std::string(node.get_fully_qualified_name()) + "@" +
      node.get_node_topics_interface()->resolve_topic_name(topic_name);
    return cie_thread_configurator::spawn_non_ros2_thread(
      thread_name.c_str(), std::move(body));
  }
  return std::thread(std::move(body));
}

}  // namespace cuda_blackboard::detail
