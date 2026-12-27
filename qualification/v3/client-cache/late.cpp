// A static owner can create the first node and retain an entity past main.
// Its destructor runs after any function-local statics created by the entity.
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <rclcpp/detail/rcl_node_mutex.hpp>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>

struct Owner
{
  rclcpp::Node::SharedPtr node;
  rclcpp::SubscriptionBase::SharedPtr subscription;
  std::weak_ptr<void> lock;

  ~Owner()
  {
    if (lock.expired()) {
      // Entity finalization calls get_rcl_node_mutex again. Avoid accessing
      // an already destroyed static while still making the defect observable.
      std::fprintf(stderr, "FAIL cache mutex expired before subscription\n");
      std::_Exit(10);
    }
    subscription.reset();
    node.reset();
    std::fprintf(stderr, "PASS late subscription release\n");
  }
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  static Owner owner;
  owner.node = std::make_shared<rclcpp::Node>(
    "late_release", rclcpp::NodeOptions().enable_rosout(false)
    .start_parameter_services(false).start_parameter_event_publisher(false));
  owner.subscription = owner.node->create_subscription<std_msgs::msg::String>(
    "late", 1, [](std_msgs::msg::String::ConstSharedPtr) {});
  owner.lock = rclcpp::detail::get_rcl_node_mutex(
    owner.node->get_node_base_interface()->get_shared_rcl_node_handle());
  rclcpp::shutdown();
  std::fprintf(stderr, "main finished\n");
}
