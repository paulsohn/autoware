// Like a transform provider first used before any other ROS node.
// Its node is released during static teardown, after main returns.
#include <rclcpp/rclcpp.hpp>
#include <rclcpp/detail/rcl_node_mutex.hpp>
#include <memory>

struct Provider
{
  rclcpp::Node::SharedPtr node;
  std::weak_ptr<rclcpp::detail::RclNodeMutex> mutex;
  ~Provider()
  {
    std::fprintf(stderr, "node alive, mutex expired=%d\n", int(mutex.expired()));
    node.reset();
    std::fprintf(stderr, "late release finished\n");
  }
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  static Provider provider;
  provider.node = std::make_shared<rclcpp::Node>(
    "late_release", rclcpp::NodeOptions().start_parameter_services(false)
    .start_parameter_event_publisher(false).enable_rosout(false));
  provider.mutex = rclcpp::detail::get_rcl_node_mutex(
    provider.node->get_node_base_interface()->get_shared_rcl_node_handle());
  rclcpp::shutdown();
  std::fprintf(stderr, "main finished\n");
}
