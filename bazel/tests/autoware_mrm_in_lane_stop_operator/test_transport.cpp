// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/system_safety/runtime/runtime.hpp"

#include <mrm_in_lane_stop_operator.hpp>

#include <gtest/gtest.h>

#include <atomic>
using namespace bazel_system_tests;
using namespace autoware::mrm_in_lane_stop_operator;
TEST(InLaneStop, ProfilesAndModeBindings)
{
  EXPECT_EQ(ModeConfig::profile_from_name("moderate"), InLaneStopTrigger::PROFILE_MODERATE);
  EXPECT_EQ(ModeConfig::profile_from_name("emergency"), InLaneStopTrigger::PROFILE_EMERGENCY);
  EXPECT_THROW(ModeConfig::profile_from_name("invalid"), std::invalid_argument);
  ModeTable table;
  table.add({"stop", InLaneStopTrigger::PROFILE_MODERATE, true, std::nullopt});
  EXPECT_EQ(table.find_by_id(10), nullptr);
  table.bind_id("other", 10);
  EXPECT_EQ(table.find_by_id(10), nullptr);
  table.bind_id("stop", 10);
  ASSERT_NE(table.find_by_id(10), nullptr);
  EXPECT_EQ(table.find_by_id(10)->name, "stop");
}
TEST(InLaneStop, RelayFailureActivationProfilesCancellationAndStoppedState)
{
  auto options = rclcpp::NodeOptions().parameter_overrides(
    {{"service_timeout_ms", 200},
     {"skip_relay_call", false},
     {"mode_names", std::vector<std::string>{"moderate", "same", "emergency"}},
     {"moderate.profile", "moderate"},
     {"same.profile", "moderate"},
     {"emergency.profile", "emergency"}});
  auto node = std::make_shared<MrmInLaneStopOperator>(options);
  auto peer = std::make_shared<wrapper::Node>("in_lane_peer");
  const std::string prefix = "/mrm_in_lane_stop_operator/";
  std::atomic<bool> reject{true}, trigger_on{false};
  std::atomic<int> relay_calls{0}, relay_on{-1}, active{-1}, profile{0}, state{0}, trigger_count{0};
  auto service = peer->create_service<ChangeTopicRelayControl>(
    prefix + "input/relay_service", [&](
                                      const ChangeTopicRelayControl::Request::SharedPtr req,
                                      ChangeTopicRelayControl::Response::SharedPtr res) {
      relay_on = req->relay_on;
      ++relay_calls;
      res->status.success = !reject;
    });
  auto info = peer->create_publisher<DrivingModeInfo>(
    prefix + "input/driving_mode_info", rclcpp::QoS(1).transient_local());
  auto requests =
    peer->create_publisher<DrivingModeRequest>(prefix + "input/driving_mode_request", 1);
  auto odometry = peer->create_publisher<Odometry>("/localization/kinematic_state", 1);
  auto trigger = peer->create_subscription<InLaneStopTrigger>(
    prefix + "output/in_lane_stop_trigger", rclcpp::QoS(1).transient_local(),
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(InLaneStopTrigger) & msg) {
      trigger_on = msg->trigger;
      profile = msg->profile;
      ++trigger_count;
    });
  auto flags = peer->create_subscription<DrivingModeFlag>(
    prefix + "output/driving_mode_active", 1,
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(DrivingModeFlag) & msg) {
      int selected = -1;
      for (const auto & item : msg->items)
        if (item.flag) selected = item.mode;
      active = selected;
    });
  auto states = peer->create_subscription<DrivingModeMrmState>(
    prefix + "output/mrm_state", 1,
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(DrivingModeMrmState) & msg) {
      for (const auto & item : msg->items)
        if (item.mode == 10) state = item.state;
    });
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(wait_until(
      [&] { return info->get_subscription_count() && requests->get_subscription_count(); }));
    DrivingModeInfo modes;
    modes.items.resize(3);
    for (size_t i = 0; i < 3; ++i) {
      modes.items[i].name = std::vector<std::string>{"moderate", "same", "emergency"}[i];
      modes.items[i].mode = 10 * (i + 1);
    }
    info->publish(modes);
    std::this_thread::sleep_for(100ms);
    DrivingModeRequest request;
    request.mode = 10;
    requests->publish(request);
    ASSERT_TRUE(wait_until([&] { return relay_calls == 1; }));
    std::this_thread::sleep_for(100ms);
    EXPECT_EQ(active, -1);
    EXPECT_EQ(relay_on, 0);
    reject = false;
    requests->publish(request);
    ASSERT_TRUE(wait_until([&] { return active == 10; }));
    EXPECT_TRUE(trigger_on);
    EXPECT_EQ(profile, InLaneStopTrigger::PROFILE_MODERATE);
    ASSERT_TRUE(wait_until(
      [&] { return state == tier4_system_msgs::msg::DrivingModeMrmStateItem::OPERATING; }));
    Odometry odom;
    odom.twist.twist.linear.x = 0.0;
    odometry->publish(odom);
    ASSERT_TRUE(wait_until(
      [&] { return state == tier4_system_msgs::msg::DrivingModeMrmStateItem::SUCCEEDED; }));
    const int calls = relay_calls;
    request.mode = 20;
    requests->publish(request);
    std::this_thread::sleep_for(150ms);
    EXPECT_EQ(active, 10);
    EXPECT_EQ(relay_calls, calls);
    request.mode = 30;
    requests->publish(request);
    ASSERT_TRUE(
      wait_until([&] { return active == 30 && profile == InLaneStopTrigger::PROFILE_EMERGENCY; }));
    request.mode = 999;
    requests->publish(request);
    ASSERT_TRUE(wait_until([&] { return active == -1 && !trigger_on && relay_on == 1; }));
    EXPECT_GE(trigger_count, 4);
  });
}
