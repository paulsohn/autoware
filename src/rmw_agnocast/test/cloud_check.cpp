#include "host_cloud_view.hpp"

#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>

#include <thread>

using namespace std::chrono_literals;
using Cloud = sensor_msgs::msg::PointCloud2;

int main(int argc, char ** argv)
{
  if (argc != 2) return 1;
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("cloud_lifetime");
  rclcpp::SubscriptionOptions options;
  options.acceptable_buffer_backends = "agnocast_host_view";
  auto sub = node->create_subscription<Cloud>(argv[1], 1, [](Cloud::ConstSharedPtr) {}, options);
  auto pub = node->create_publisher<Cloud>(argv[1], 1);
  if (!pub->can_loan_messages()) return 2;
  auto loan = pub->borrow_loaned_message();
  auto & cloud = loan.get();
  cloud.height = cloud.point_step = 1;
  cloud.row_step = cloud.width = 4096;
  cloud.data.resize(cloud.width);
  cloud.data[0] = 81;
  const auto address = cloud.data.data();
  pub->publish(std::move(loan));

  std::weak_ptr<const std::vector<uint8_t>> owner;
  {
    Cloud received;
    rclcpp::MessageInfo info;
    const auto deadline = std::chrono::steady_clock::now() + 3s;
    while (!sub->take(received, info)) {
      if (std::chrono::steady_clock::now() >= deadline) return 3;
      std::this_thread::sleep_for(1ms);
    }
    const auto & view = dynamic_cast<const rmw_agnocast::HostCloudView &>(*received.data.get_impl());
    if (view.bytes().data() != address || view.bytes().size() != 4096) return 4;
    owner = view.owner();
    // A retained view must pin the IPC route even after the ROS endpoints disappear.
    sub.reset();
    pub.reset();
    if (owner.expired() || view.bytes().front() != 81) return 5;
    auto copy = received;
    if (copy.data.get_backend_type() != "cpu" || copy.data[0] != 81) return 6;
    copy.data[0] = 42;
    if (view.bytes().front() != 81) return 7;
  }
  if (!owner.expired()) return 8;
  node.reset();
  rclcpp::shutdown();
}
