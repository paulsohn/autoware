// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <autoware_command_mode_decider/plugin.hpp>
#include <autoware_command_mode_types/modes.hpp>
#include <pluginlib/class_loader.hpp>

#include <autoware_adapi_v1_msgs/msg/mrm_state.hpp>
#include <autoware_adapi_v1_msgs/msg/operation_mode_state.hpp>
#include <autoware_system_msgs/srv/change_operation_mode.hpp>

#include <gtest/gtest.h>

namespace decider = autoware::command_mode_decider;
namespace modes = autoware::command_mode_types::modes;
using State = autoware_adapi_v1_msgs::msg::OperationModeState;
using Mrm = autoware_adapi_v1_msgs::msg::MrmState;

class DefaultDecider : public ::testing::Test
{
protected:
  pluginlib::ClassLoader<decider::DeciderPlugin> loader{
    "autoware_command_mode_decider", "autoware::command_mode_decider::DeciderPlugin"};
  std::shared_ptr<decider::DeciderPlugin> policy;
  std::shared_ptr<rclcpp::Node> node;
  decider::CommandModeStatusTable table;
  void SetUp() override
  {
    policy = loader.createSharedInstance("autoware::command_mode_decider::CommandModeDecider");
    node = std::make_shared<rclcpp::Node>("default_decider_test");
    policy->construct(node.get());
    policy->initialize();
    table.init(
      {modes::manual, modes::stop, modes::autonomous, modes::local, modes::remote,
       modes::emergency_stop, modes::comfortable_stop, modes::pull_over});
  }
  void available(uint16_t mode, bool enabled = true, bool drivable = true)
  {
    decider::AvailabilityMessage flag;
    flag.mode = mode;
    flag.available = enabled;
    table.set(flag, node->now());
    table.set(mode, drivable, node->now());
  }
  void expect(uint16_t requested, bool autoware_control, uint16_t selected)
  {
    EXPECT_EQ(
      policy->decide({autoware_control, requested}, table), std::vector<uint16_t>{selected});
  }
};

TEST_F(DefaultDecider, ConvertsOperationAndMrmModes)
{
  using Request = autoware_system_msgs::srv::ChangeOperationMode::Request;
  for (const auto & [operation, mode] : std::vector<std::pair<uint16_t, uint16_t>>{
         {Request::STOP, modes::stop},
         {Request::AUTONOMOUS, modes::autonomous},
         {Request::LOCAL, modes::local},
         {Request::REMOTE, modes::remote}}) {
    EXPECT_EQ(policy->from_operation_mode(operation), mode);
    EXPECT_EQ(policy->to_operation_mode(mode), operation);
  }
  EXPECT_EQ(policy->from_operation_mode(65535), modes::unknown);
  EXPECT_EQ(policy->to_operation_mode(modes::manual), State::UNKNOWN);
  EXPECT_EQ(policy->to_mrm_behavior(modes::emergency_stop), Mrm::EMERGENCY_STOP);
  EXPECT_EQ(policy->to_mrm_behavior(modes::comfortable_stop), Mrm::COMFORTABLE_STOP);
  EXPECT_EQ(policy->to_mrm_behavior(modes::pull_over), Mrm::PULL_OVER);
  EXPECT_EQ(policy->to_mrm_behavior(modes::autonomous), Mrm::NONE);
}

TEST_F(DefaultDecider, AutowareRequestRequiresDrivabilityWhileManualDoesNot)
{
  available(modes::autonomous, true, false);
  available(modes::emergency_stop);
  expect(modes::autonomous, true, modes::emergency_stop);
  expect(modes::autonomous, false, modes::autonomous);
}

TEST_F(DefaultDecider, RetainsSelectedModeUntilAvailabilityIsLost)
{
  available(modes::autonomous);
  available(modes::emergency_stop);
  expect(modes::autonomous, true, modes::autonomous);
  available(modes::autonomous, true, false);
  expect(modes::autonomous, true, modes::autonomous);
  available(modes::autonomous, false, false);
  expect(modes::autonomous, true, modes::emergency_stop);
}

TEST_F(DefaultDecider, FallsBackInMrmOrderAndRecoversToRequestedMode)
{
  for (auto mode : {modes::pull_over, modes::comfortable_stop, modes::emergency_stop})
    available(mode, true, false);
  expect(modes::autonomous, true, modes::pull_over);
  available(modes::pull_over, false);
  expect(modes::autonomous, true, modes::comfortable_stop);
  available(modes::comfortable_stop, false);
  expect(modes::autonomous, true, modes::emergency_stop);
  available(modes::emergency_stop, false);
  expect(modes::autonomous, true, modes::unknown);
  available(modes::autonomous);
  expect(modes::autonomous, true, modes::autonomous);
}

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  rclcpp::init(0, nullptr);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
