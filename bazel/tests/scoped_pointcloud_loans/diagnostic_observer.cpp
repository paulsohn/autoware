// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <autoware_internal_msgs/msg/published_time.hpp>
#include <rclcpp/rclcpp.hpp>

#include <chrono>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <thread>
#include <utility>

int main(int argc, char ** argv)
{
  try {
    if (argc != 3) throw std::runtime_error("expected readiness and result paths");
    rclcpp::init(argc, argv);
    auto node = std::make_shared<rclcpp::Node>("cold_crop_observer");
    const std::string topic = "/output/debug/published_time";
    if (node->count_publishers(topic)) throw std::runtime_error("expected a cold diagnostic publisher");
    size_t received = 0;
    std::pair<int32_t, uint32_t> previous{};
    auto subscription = node->create_subscription<autoware_internal_msgs::msg::PublishedTime>(
      topic, 10, [&](const autoware_internal_msgs::msg::PublishedTime & message) {
        const auto stamp = std::make_pair(message.header.stamp.sec, message.header.stamp.nanosec);
        if (stamp == std::make_pair(int32_t{0}, uint32_t{0}) || stamp <= previous) {
          throw std::runtime_error("diagnostic stamps must be nonzero, distinct and ordered");
        }
        previous = stamp;
        ++received;
      });
    std::ofstream(argv[1]) << "ready\n";
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(45);
    while (rclcpp::ok() && received < 60 && std::chrono::steady_clock::now() < deadline) {
      rclcpp::spin_some(node);
      std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    if (received != 60) throw std::runtime_error("expected 60 cold diagnostic samples");
    std::ofstream(argv[2]) << received << '\n';
    subscription.reset();
    node.reset();
    rclcpp::shutdown();
    return 0;
  } catch (const std::exception & error) {
    std::cerr << error.what() << '\n';
    if (rclcpp::ok()) rclcpp::shutdown();
    return 1;
  }
}
