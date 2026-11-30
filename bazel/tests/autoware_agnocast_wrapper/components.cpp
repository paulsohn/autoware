// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <autoware/agnocast_wrapper/node.hpp>
#include <autoware/agnocast_wrapper/runtime.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rclcpp_components/register_node_macro.hpp>

#include <chrono>
#include <iostream>
#include <stdexcept>

namespace constructor_shutdown
{
class WrapperNode : public autoware::agnocast_wrapper::Node
{
public:
  explicit WrapperNode(const rclcpp::NodeOptions & options) : Node("shutdown_wrapper", options)
  {
    autoware::agnocast_wrapper::shutdown();
    std::cout << "constructor shutdown complete" << std::endl;
  }
  ~WrapperNode() override { std::cout << "node destroyed" << std::endl; }
};

class RosNode : public rclcpp::Node
{
public:
  explicit RosNode(const rclcpp::NodeOptions & options) : Node("shutdown_ros", options)
  {
    autoware::agnocast_wrapper::shutdown();
    std::cout << "constructor shutdown complete" << std::endl;
  }
  ~RosNode() override { std::cout << "node destroyed" << std::endl; }
};

class SpinningNode : public autoware::agnocast_wrapper::Node
{
public:
  explicit SpinningNode(const rclcpp::NodeOptions & options) : Node("shutdown_spinning", options)
  {
    timer_ = create_wall_timer(std::chrono::milliseconds(20), [] {
      std::cout << "timer callback reached" << std::endl;
      autoware::agnocast_wrapper::shutdown();
    });
  }
  ~SpinningNode() override { std::cout << "node destroyed" << std::endl; }

private:
  AUTOWARE_TIMER_PTR timer_;
};

class ThrowNode : public autoware::agnocast_wrapper::Node
{
public:
  explicit ThrowNode(const rclcpp::NodeOptions & options) : Node("shutdown_throw", options)
  {
    autoware::agnocast_wrapper::shutdown();
    throw std::runtime_error("expected constructor failure");
  }
};
}  // namespace constructor_shutdown

RCLCPP_COMPONENTS_REGISTER_NODE(constructor_shutdown::WrapperNode)
RCLCPP_COMPONENTS_REGISTER_NODE(constructor_shutdown::RosNode)
RCLCPP_COMPONENTS_REGISTER_NODE(constructor_shutdown::ThrowNode)
RCLCPP_COMPONENTS_REGISTER_NODE(constructor_shutdown::SpinningNode)
