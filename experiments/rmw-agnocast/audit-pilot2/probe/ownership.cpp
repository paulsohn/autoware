#include "lifecycle.hpp"

#include <rclcpp/rclcpp.hpp>

#include <sensor_msgs/msg/point_cloud2.hpp>
#include <std_msgs/msg/string.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <iostream>
#include <thread>

template <class Message>
void exercise(rclcpp::Node & node, bool cross, bool publish)
{
  auto pub = node.create_publisher<Message>("ownership", 4);
  if (!pub->can_loan_messages()) throw std::runtime_error("no middleware loan");
  auto loan = pub->borrow_loaned_message();
  auto finish = [&, message = std::move(loan)]() mutable {
    if (publish) pub->publish(std::move(message));
  };
  if (cross) {
    std::thread worker(std::move(finish));
    worker.join();
  } else {
    finish();
  }
}

int main(int argc, char ** argv)
{
  if (argc != 4) return 2;
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node("ownership_test");
    const std::string type = argv[1];
    const std::string mode = argv[2];
    const bool cross = mode == "handoff";
    const bool publish = std::string(argv[3]) == "publish";
    if (type == "reuse")
      reuse_destination(node, mode == "before_take");
    else if (type == "shutdown_fixed")
      shutdown_order<std_msgs::msg::UInt64>(node, mode == "shutdown_first");
    else if (type == "shutdown_cloud")
      shutdown_order<sensor_msgs::msg::PointCloud2>(node, mode == "shutdown_first");
    else if (type == "fixed")
      exercise<std_msgs::msg::UInt64>(node, cross, publish);
    else if (type == "string")
      exercise<std_msgs::msg::String>(node, cross, publish);
    else if (type == "cloud")
      exercise<sensor_msgs::msg::PointCloud2>(node, cross, publish);
    else
      return 2;
  }
  if (rclcpp::ok()) rclcpp::shutdown();
  std::cout << "completed" << std::endl;
}
