// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/system_safety/runtime/runtime.hpp"

#include <redundancy_command_selector.hpp>

#include <gtest/gtest.h>

#include <atomic>
using namespace bazel_system_tests;
using Selector = autoware::simulator::redundancy_command_selector::RedundancyCommandSelector;
using Active = tier4_system_msgs::msg::ActiveControlUnit;
template <class M>
void set_value(M & m, int value)
{
  m.command = value;
}
void set_value(autoware_control_msgs::msg::Control & m, int value)
{
  m.longitudinal.velocity = value;
}
template <class M>
int get_value(const M & m)
{
  return m.command;
}
int get_value(const autoware_control_msgs::msg::Control & m)
{
  return m.longitudinal.velocity;
}
template <class M>
void check_channel(const std::string & channel)
{
  auto node = std::make_shared<Selector>(
    rclcpp::NodeOptions().parameter_overrides({{"main_ecu_id", 1}, {"sub_ecu_id", 2}}));
  auto peer = std::make_shared<wrapper::Node>("selector_peer_" + channel);
  const std::string base = "/redundancy_command_selector/";
  auto main = peer->create_publisher<M>(base + "input/main/" + channel, 10);
  auto sub = peer->create_publisher<M>(base + "input/sub/" + channel, 10);
  auto active = peer->create_publisher<Active>(
    base + "input/active_control_unit", rclcpp::QoS(1).transient_local());
  std::atomic<int> last{0}, count{0};
  auto output = peer->create_subscription<M>(
    base + "output/" + channel, 10, [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(M) & m) {
      last = get_value(*m);
      ++count;
    });
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(wait_until([&] {
      return main->get_subscription_count() && sub->get_subscription_count() &&
             active->get_subscription_count();
    }));
    M a, b;
    set_value(a, 1);
    set_value(b, 2);
    auto selected = [&](int expected) {
      const int before = count;
      return wait_until([&] {
        main->publish(a);
        sub->publish(b);
        return count > before && last == expected;
      });
    };
    ASSERT_TRUE(selected(1));
    auto switch_to = [&](std::vector<uint8_t> ids, int expected) {
      Active msg;
      msg.ids = std::move(ids);
      active->publish(msg);
      return selected(expected);
    };
    ASSERT_TRUE(switch_to({2}, 2));
    for (const auto & ids : {std::vector<uint8_t>{1, 2}, std::vector<uint8_t>{}}) {
      ASSERT_TRUE(switch_to(ids, 2));
      std::this_thread::sleep_for(100ms);
      ASSERT_TRUE(selected(2));
      // Once drained, inactive inputs must produce no further output.
      std::this_thread::sleep_for(150ms);
      const int before = count;
      main->publish(a);
      std::this_thread::sleep_for(150ms);
      EXPECT_EQ(count, before);
    }
    ASSERT_TRUE(switch_to({1}, 1));
  });
}
TEST(RedundancyCommandSelector, Control)
{
  check_channel<autoware_control_msgs::msg::Control>("control_command");
}
TEST(RedundancyCommandSelector, Gear)
{
  check_channel<autoware_vehicle_msgs::msg::GearCommand>("gear_command");
}
TEST(RedundancyCommandSelector, Hazard)
{
  check_channel<autoware_vehicle_msgs::msg::HazardLightsCommand>("hazard_lights_command");
}
TEST(RedundancyCommandSelector, Turn)
{
  check_channel<autoware_vehicle_msgs::msg::TurnIndicatorsCommand>("turn_indicators_command");
}
