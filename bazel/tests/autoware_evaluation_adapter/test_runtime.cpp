// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/system_safety/runtime/runtime.hpp"

#include <autoware_engage.hpp>
#include <velocity_limit.hpp>

#include <gtest/gtest.h>

#include <atomic>
#include <future>
using namespace bazel_system_tests;
using Status = tier4_external_api_msgs::msg::ResponseStatus;
using Engage = tier4_external_api_msgs::srv::Engage;
using Change = autoware_adapi_v1_msgs::srv::ChangeOperationMode;
using Mode = autoware_adapi_v1_msgs::msg::OperationModeState;
using SetVelocity = tier4_external_api_msgs::srv::SetVelocityLimit;
using Velocity = autoware_internal_planning_msgs::msg::VelocityLimit;
TEST(EvaluationAdapter, EngageUnavailableRejectedSuccessfulIgnoredAndStop)
{
  auto node = std::make_shared<autoware::evaluation_adapter::AutowareEngage>(rclcpp::NodeOptions());
  auto peer = std::make_shared<wrapper::Node>("engage_peer");
  auto client = peer->create_client<Engage>("/api/external/set/engage");
  auto mode =
    peer->create_publisher<Mode>("/api/operation_mode/state", rclcpp::QoS(1).transient_local());
  std::atomic<bool> accepted{false};
  std::atomic<int> auto_calls{0}, stop_calls{0};
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(client->wait_for_service(5s));
    auto call = [&](bool engage) {
      auto request = std::make_shared<Engage::Request>();
      request->engage = engage;
      auto future = client->async_send_request(request);
      EXPECT_EQ(future.wait_for(5s), std::future_status::ready);
      return future.wait_for(0s) == std::future_status::ready ? future.get()->status : Status();
    };
    EXPECT_EQ(call(true).code, Status::ERROR);
    auto autonomous = peer->create_service<Change>(
      "/api/operation_mode/change_to_autonomous",
      [&](const Change::Request::SharedPtr, Change::Response::SharedPtr response) {
        ++auto_calls;
        response->status.success = accepted;
        response->status.message = "policy response";
      });
    auto stop = peer->create_service<Change>(
      "/api/operation_mode/change_to_stop",
      [&](const Change::Request::SharedPtr, Change::Response::SharedPtr response) {
        ++stop_calls;
        response->status.success = true;
      });
    ASSERT_TRUE(wait_until([&] { return call(true).message == "policy response"; }));
    EXPECT_EQ(call(true).code, Status::ERROR);
    accepted = true;
    EXPECT_EQ(call(true).code, Status::SUCCESS);
    ASSERT_TRUE(wait_until([&] { return mode->get_subscription_count() > 0; }));
    Mode state;
    state.mode = Mode::AUTONOMOUS;
    mode->publish(state);
    ASSERT_TRUE(wait_until([&] { return call(true).code == Status::IGNORED; }));
    const int before = auto_calls;
    EXPECT_EQ(call(true).code, Status::IGNORED);
    EXPECT_EQ(auto_calls, before);
    EXPECT_EQ(call(false).code, Status::SUCCESS);
    EXPECT_GT(stop_calls, 0);
    state.mode = Mode::STOP;
    mode->publish(state);
    ASSERT_TRUE(wait_until([&] { return call(true).code == Status::SUCCESS; }));
  });
}
TEST(EvaluationAdapter, VelocityReadinessPublicationAndLateSubscription)
{
  auto node = std::make_shared<autoware::evaluation_adapter::VelocityLimit>(rclcpp::NodeOptions());
  auto peer = std::make_shared<wrapper::Node>("velocity_peer");
  auto client = peer->create_client<SetVelocity>("/api/autoware/set/velocity_limit");
  auto current = peer->create_publisher<Velocity>(
    "/planning/scenario_planning/current_max_velocity", rclcpp::QoS(1).transient_local());
  std::atomic<double> velocity{-1.0};
  std::atomic<bool> stamped{false};
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(client->wait_for_service(5s));
    auto call = [&] {
      auto request = std::make_shared<SetVelocity::Request>();
      request->velocity = 7.5;
      auto future = client->async_send_request(request);
      EXPECT_EQ(future.wait_for(5s), std::future_status::ready);
      return future.wait_for(0s) == std::future_status::ready ? future.get()->status.code
                                                              : Status::ERROR;
    };
    EXPECT_EQ(call(), Status::ERROR);
    ASSERT_TRUE(wait_until([&] { return current->get_subscription_count() > 0; }));
    current->publish(Velocity());
    ASSERT_TRUE(wait_until([&] { return call() == Status::SUCCESS; }));
    auto late = peer->create_subscription<Velocity>(
      "/planning/scenario_planning/max_velocity_default", rclcpp::QoS(1).transient_local(),
      [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Velocity) & m) {
        velocity = m->max_velocity;
        stamped = m->stamp.sec != 0 || m->stamp.nanosec != 0;
      });
    ASSERT_TRUE(wait_until([&] { return velocity == 7.5; }));
    EXPECT_TRUE(stamped);
  });
}
