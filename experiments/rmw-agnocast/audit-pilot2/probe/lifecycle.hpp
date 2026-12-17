#pragma once
#include <agnocast_buffer/agnocast_buffer.hpp>
#include <rclcpp/rclcpp.hpp>

#include <sensor_msgs/msg/point_cloud2.hpp>

#include <chrono>
#include <iostream>
#include <thread>

void reuse_destination(rclcpp::Node & node, bool release_first)
{
  using Cloud = sensor_msgs::msg::PointCloud2;
  using Bytes = std::vector<uint8_t>;
  auto sub = node.create_subscription<Cloud>("reuse", 1, [](const Cloud &) {});
  auto pub = node.create_publisher<Cloud>("reuse", 1);
  rclcpp::GuardCondition wake;
  Cloud destination;
  auto release = [&wake](const Bytes * data) {
    delete data;
    std::cerr << "release started" << std::endl;
    wake.trigger();
    std::cerr << "release completed" << std::endl;
  };
  destination.data = rosidl::Buffer<uint8_t>(std::make_unique<agnocast_buffer::AgnocastBufferImpl>(
    std::shared_ptr<const Bytes>(new Bytes(128), release)));
  if (release_first) destination.data = rosidl::Buffer<uint8_t>{};
  Cloud source;
  source.data.resize(128, 42);
  pub->publish(source);
  rclcpp::MessageInfo info;
  auto until = std::chrono::steady_clock::now() + std::chrono::seconds(2);
  while (!sub->take(destination, info)) {
    if (std::chrono::steady_clock::now() >= until) throw std::runtime_error("no sample");
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
  if (destination.data[0] != 42) throw std::runtime_error("incorrect sample");
}

template <class Message>
void shutdown_order(rclcpp::Node & node, bool early)
{
  auto pub = node.create_publisher<Message>("shutdown_order", 4);
  if (!pub->can_loan_messages()) throw std::runtime_error("no middleware loan");
  {
    auto loan = pub->borrow_loaned_message();
    if (early) rclcpp::shutdown();
  }
  std::cerr << "loan scope ended" << std::endl;
  pub.reset();
  std::cerr << "publisher released" << std::endl;
}
