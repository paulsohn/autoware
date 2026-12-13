#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>

#include <thread>

using namespace std::chrono_literals;

// Exercise two independent generated layouts through the same serialized route.
template<typename Message>
bool roundtrip(rclcpp::Node & node, const std::string & topic, Message message)
{
  auto sub = node.create_subscription<Message>(topic, 1, [](const Message &) {});
  auto pub = node.create_publisher<Message>(topic, 1);
  if (pub->can_loan_messages()) return false;
  message.header.frame_id = "sensor";
  message.height = 1;
  message.width = 4096;
  message.data.resize(message.width);
  message.data[0] = 81;
  message.data[4095] = 42;
  pub->publish(message);
  message.data[0] = 0;

  Message received;
  rclcpp::MessageInfo info;
  const auto deadline = std::chrono::steady_clock::now() + 3s;
  while (!sub->take(received, info)) {
    if (std::chrono::steady_clock::now() >= deadline) return false;
    std::this_thread::sleep_for(1ms);
  }
  sub.reset();
  pub.reset();
  message.data[0] = 81;
  return received.data.get_backend_type() == "cpu" && received == message;
}

int main(int argc, char ** argv)
{
  if (argc != 2) return 1;
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("buffer_roundtrip");
  sensor_msgs::msg::PointCloud2 cloud;
  cloud.point_step = 1;
  cloud.row_step = 4096;
  sensor_msgs::msg::Image image;
  image.encoding = "mono8";
  image.step = 4096;
  if (!roundtrip(*node, std::string(argv[1]) + "/cloud", cloud)) return 2;
  if (!roundtrip(*node, std::string(argv[1]) + "/image", image)) return 3;
  node.reset();
  rclcpp::shutdown();
}
