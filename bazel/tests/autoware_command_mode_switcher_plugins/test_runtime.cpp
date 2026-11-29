// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <autoware_command_mode_switcher/command_plugin.hpp>
#include <autoware_command_mode_types/modes.hpp>
#include <autoware_command_mode_types/sources.hpp>
#include <pluginlib/class_loader.hpp>
#include <rclcpp/parameter_map.hpp>

#include <autoware_internal_planning_msgs/msg/velocity_limit.hpp>
#include <autoware_internal_planning_msgs/msg/velocity_limit_clear_command.hpp>
#include <autoware_vehicle_msgs/msg/hazard_lights_command.hpp>
#include <nav_msgs/msg/odometry.hpp>
#include <tier4_system_msgs/msg/mode_change_available.hpp>

#include <gtest/gtest.h>

#include <chrono>
#include <functional>
#include <memory>
#include <thread>

namespace sw = autoware::command_mode_switcher;
namespace modes = autoware::command_mode_types::modes;
namespace sources = autoware::command_mode_types::sources;
using namespace std::chrono_literals;

class SwitcherPlugins : public ::testing::Test
{
protected:
  pluginlib::ClassLoader<sw::CommandPlugin> loader{
    "autoware_command_mode_switcher", "autoware::command_mode_switcher::CommandPlugin"};
  std::shared_ptr<rclcpp::Node> node, peer;
  rclcpp::executors::SingleThreadedExecutor executor;
  void SetUp() override
  {
    const auto share =
      ament_index_cpp::get_package_share_directory("autoware_command_mode_switcher");
    std::vector<rclcpp::Parameter> parameters;
    for (const auto & [name, values] :
         rclcpp::parameter_map_from_yaml_file(share + "/config/default.param.yaml")) {
      (void)name;
      parameters.insert(parameters.end(), values.begin(), values.end());
    }
    node = std::make_shared<rclcpp::Node>(
      "switcher_plugins", rclcpp::NodeOptions().parameter_overrides(parameters));
    peer = std::make_shared<rclcpp::Node>("switcher_plugins_peer");
    executor.add_node(node);
    executor.add_node(peer);
  }
  std::shared_ptr<sw::CommandPlugin> plugin(const std::string & type)
  {
    const auto full = "autoware::command_mode_switcher::" + type;
    auto p = loader.createSharedInstance(full);
    p->construct(node.get());
    p->set_plugin_name(full);
    p->initialize();
    return p;
  }
  bool wait(const std::function<bool()> & condition, const std::function<void()> & publish = [] {})
  {
    const auto deadline = std::chrono::steady_clock::now() + 3s;
    do {
      publish();
      executor.spin_some();
      if (condition()) return true;
      std::this_thread::sleep_for(5ms);
    } while (std::chrono::steady_clock::now() < deadline);
    return condition();
  }
};

TEST_F(SwitcherPlugins, AllSevenFactoriesAndCommandIdentities)
{
  struct Expected
  {
    std::string type;
    uint16_t mode, source;
  };
  const std::vector<Expected> entries{
    {"StopSwitcher", modes::stop, sources::stop},
    {"AutonomousSwitcher", modes::autonomous, sources::main},
    {"LocalSwitcher", modes::local, sources::local},
    {"RemoteSwitcher", modes::remote, sources::remote},
    {"EmergencyStopSwitcher", modes::emergency_stop, sources::emergency_stop},
    {"ComfortableStopSwitcher", modes::comfortable_stop, sources::main},
    {"PullOverSwitcher", modes::pull_over, sources::main}};
  EXPECT_EQ(loader.getDeclaredClasses().size(), entries.size());
  for (const auto & expected : entries) {
    auto p = plugin(expected.type);
    EXPECT_EQ(p->mode(), expected.mode);
    EXPECT_EQ(p->source(), expected.source);
    EXPECT_TRUE(p->autoware_control());
    if (expected.mode != modes::comfortable_stop) {
      EXPECT_TRUE(p->update_source_state(true).enabled);
      EXPECT_TRUE(p->update_source_state(false).disabled);
      EXPECT_EQ(p->update_mrm_state(), sw::MrmState::Normal);
    }
  }
}

TEST_F(SwitcherPlugins, AutonomousCompletionFollowsPublishedFlag)
{
  auto p = plugin("AutonomousSwitcher");
  auto pub = peer->create_publisher<tier4_system_msgs::msg::ModeChangeAvailable>(
    "/switcher_plugins/command_mode/transition/completed", 1);
  EXPECT_FALSE(p->get_transition_completed());
  tier4_system_msgs::msg::ModeChangeAvailable msg;
  msg.available = true;
  ASSERT_TRUE(wait([&] { return p->get_transition_completed(); }, [&] { pub->publish(msg); }));
  msg.available = false;
  ASSERT_TRUE(wait([&] { return !p->get_transition_completed(); }, [&] { pub->publish(msg); }));
}

TEST_F(SwitcherPlugins, ComfortableStopPublishesConstraintsHazardsAndCancellation)
{
  using Limit = autoware_internal_planning_msgs::msg::VelocityLimit;
  using Clear = autoware_internal_planning_msgs::msg::VelocityLimitClearCommand;
  using Hazard = autoware_vehicle_msgs::msg::HazardLightsCommand;
  auto p = plugin("ComfortableStopSwitcher");
  Limit limit;
  bool limited = false, cleared = false;
  uint8_t hazard = Hazard::NO_COMMAND;
  auto limits = peer->create_subscription<Limit>(
    "/planning/scenario_planning/max_velocity_candidates", rclcpp::QoS(1).transient_local(),
    [&](const Limit & m) {
      limit = m;
      limited = true;
    });
  auto clears = peer->create_subscription<Clear>(
    "/planning/scenario_planning/clear_velocity_limit", rclcpp::QoS(1).transient_local(),
    [&](const Clear & m) { cleared = m.command && m.sender == "comfortable_stop_switcher"; });
  auto hazards = peer->create_subscription<Hazard>(
    "/system/hazard_lights_cmd", 1, [&](const Hazard & m) { hazard = m.command; });
  auto odom = peer->create_publisher<nav_msgs::msg::Odometry>("/localization/kinematic_state", 1);
  EXPECT_EQ(p->update_mrm_state(), sw::MrmState::Normal);
  EXPECT_TRUE(p->update_source_state(true).enabled);
  ASSERT_TRUE(wait([&] { return limited && hazard == Hazard::ENABLE; }));
  EXPECT_FLOAT_EQ(limit.max_velocity, 0.0F);
  EXPECT_TRUE(limit.use_constraints);
  EXPECT_FLOAT_EQ(limit.constraints.min_acceleration, -1.0F);
  EXPECT_FLOAT_EQ(limit.constraints.min_jerk, -0.6F);
  EXPECT_FLOAT_EQ(limit.constraints.max_jerk, 0.6F);
  EXPECT_EQ(p->update_mrm_state(), sw::MrmState::Operating);
  nav_msgs::msg::Odometry state;
  state.twist.twist.linear.x = 2.0;
  ASSERT_TRUE(
    wait([&] { return odom->get_subscription_count() > 0; }, [&] { odom->publish(state); }));
  EXPECT_EQ(p->update_mrm_state(), sw::MrmState::Operating);
  state.twist.twist.linear.x = 0.0;
  ASSERT_TRUE(wait(
    [&] { return p->update_mrm_state() == sw::MrmState::Succeeded; },
    [&] { odom->publish(state); }));
  EXPECT_TRUE(p->update_source_state(false).disabled);
  EXPECT_EQ(p->update_mrm_state(), sw::MrmState::Normal);
  ASSERT_TRUE(wait([&] { return cleared && hazard == Hazard::DISABLE; }));
}

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  rclcpp::init(0, nullptr);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
