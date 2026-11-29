// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/system_safety/runtime/runtime.hpp"

#include <mrm_reset_manager.hpp>

#include <gtest/gtest.h>

#include <atomic>
using namespace bazel_system_tests;
using autoware::mrm_reset_manager::MrmResetManager;
using Local = autoware_adapi_v1_msgs::msg::LocalizationInitializationState;
using Route = autoware_adapi_v1_msgs::msg::RouteState;
using Mode = autoware_adapi_v1_msgs::msg::OperationModeState;
using Flag = std_srvs::srv::SetBool;
using Diag = tier4_system_msgs::srv::ResetDiagGraph;
using Switch = tier4_system_msgs::srv::ResetRedundancySwitcher;
using Reset = tier4_external_api_msgs::srv::ResetMrm;
class ResetManager : public ::testing::TestWithParam<std::pair<bool, bool>>
{
};
TEST_P(ResetManager, InitializationReadinessFailureTimeoutAndRecovery)
{
  const auto [redundant, ready_actions] = GetParam();
  const std::string profile = std::to_string(redundant) + std::to_string(ready_actions);
  const std::string ns = "/reset_case_" + profile;
  auto peer = std::make_shared<wrapper::Node>("reset_peer_" + profile);
  const std::string prefix = ns + "/autoware_mrm_reset_manager/";
  std::atomic<int> aggregator{-1}, interface{-1}, switches{0}, diag_calls{0}, init_attempts{0};
  std::atomic<int> diag_behavior{0};
  auto agg = peer->create_service<Flag>(
    prefix + "output/set_aggregator_initializing",
    [&](const Flag::Request::SharedPtr req, Flag::Response::SharedPtr res) {
      res->success = ++init_attempts > 1;
      if (res->success) aggregator = req->data;
    });
  auto iface = peer->create_service<Flag>(
    prefix + "output/set_redundancy_switcher_interface_initializing",
    [&](const Flag::Request::SharedPtr req, Flag::Response::SharedPtr res) {
      interface = req->data;
      res->success = true;
    });
  auto sw = peer->create_service<Switch>(
    prefix + "output/reset_redundancy_switcher",
    [&](const Switch::Request::SharedPtr, Switch::Response::SharedPtr res) {
      ++switches;
      res->status.success = true;
    });
  auto diag = peer->create_service<Diag>(
    prefix + "output/reset_diag_graph",
    [&](const Diag::Request::SharedPtr, Diag::Response::SharedPtr res) {
      ++diag_calls;
      const int behavior = diag_behavior;
      if (behavior == 2) std::this_thread::sleep_for(250ms);
      res->status.success = behavior == 0;
      res->status.message = behavior ? "injected diagnostic failure" : "";
    });
  auto options = rclcpp::NodeOptions().arguments({"--ros-args", "-r", "__ns:=" + ns});
  auto node = std::make_shared<MrmResetManager>(options.parameter_overrides(
    {{"service_timeout_ms", 100},
     {"is_redundant", redundant},
     {"enable_autoware_ready_actions", ready_actions}}));
  auto local = peer->create_publisher<Local>(
    prefix + "input/localization_initialization_state", rclcpp::QoS(1).transient_local());
  auto route =
    peer->create_publisher<Route>(prefix + "input/route_state", rclcpp::QoS(1).transient_local());
  auto mode = peer->create_publisher<Mode>(
    prefix + "input/operation_mode_state", rclcpp::QoS(1).transient_local());
  auto reset = peer->create_client<Reset>(prefix + "input/reset_mrm");
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(wait_until([&] { return aggregator == 1 && (!redundant || interface == 1); }, 8s));
    EXPECT_GE(init_attempts, 2);
    EXPECT_EQ(switches, redundant ? 1 : 0);
    EXPECT_EQ(diag_calls, 0);
    if (!ready_actions) {
      const int before = switches;
      ASSERT_TRUE(wait_until([&] { return switches > before; }, 6s));
    }
    Local l;
    l.state = Local::UNINITIALIZED;
    Route r;
    r.state = Route::UNSET;
    Mode m;
    m.is_autoware_control_enabled = false;
    local->publish(l);
    route->publish(r);
    mode->publish(m);
    std::this_thread::sleep_for(150ms);
    EXPECT_EQ(aggregator, 1);
    l.state = Local::INITIALIZED;
    r.state = Route::SET;
    m.is_autoware_control_enabled = true;
    local->publish(l);
    route->publish(r);
    mode->publish(m);
    if (ready_actions) {
      ASSERT_TRUE(wait_until([&] { return aggregator == 0 && (!redundant || interface == 0); }));
    } else {
      std::this_thread::sleep_for(150ms);
      EXPECT_EQ(aggregator, 1);
    }
    ASSERT_TRUE(wait_until([&] { return reset->service_is_ready(); }));
    for (int behavior : {0, 1, 2, 0}) {
      diag_behavior = behavior;
      auto response = reset->async_send_request(std::make_shared<Reset::Request>());
      ASSERT_TRUE(wait_until([&] { return response.wait_for(0s) == std::future_status::ready; }));
      const auto result = response.get();
      EXPECT_EQ(
        result->status.code, behavior == 0 ? tier4_external_api_msgs::msg::ResponseStatus::SUCCESS
                                           : tier4_external_api_msgs::msg::ResponseStatus::ERROR);
      if (behavior) EXPECT_FALSE(result->status.message.empty());
      if (behavior == 2) std::this_thread::sleep_for(300ms);
    }
    EXPECT_EQ(diag_calls, 4);
    if (!redundant) {
      EXPECT_EQ(switches, 0);
      EXPECT_EQ(interface, -1);
    }
  });
}
INSTANTIATE_TEST_SUITE_P(
  Profiles, ResetManager,
  ::testing::Values(std::pair{true, true}, std::pair{false, true}, std::pair{true, false}));
