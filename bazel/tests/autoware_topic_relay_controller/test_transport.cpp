// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/system_safety/runtime/runtime.hpp"

#include <topic_relay_controller_node.hpp>

#include <std_msgs/msg/int32.hpp>

#include <gtest/gtest.h>

#include <atomic>
using namespace bazel_system_tests;
using autoware::topic_relay_controller::TopicRelayController;
using Relay = tier4_system_msgs::srv::ChangeTopicRelayControl;
class RelayController : public ::testing::TestWithParam<int>
{
};
TEST_P(RelayController, SerializedKeepLastThrottleAndTransformProfiles)
{
  using Value = std_msgs::msg::Int32;
  using TF = tf2_msgs::msg::TFMessage;
  const int profile = GetParam();
  const bool transform = profile == 3;
  const std::string input = transform ? "/tf" : "/relay/input";
  const std::string output = "/relay/output";
  auto options = rclcpp::NodeOptions().parameter_overrides(
    {{"topic", input},
     {"remap_topic", output},
     {"topic_type", "std_msgs/msg/Int32"},
     {"enable_relay_control", true},
     {"srv_name", "/relay/control"},
     {"enable_keep_publishing", profile == 1},
     {"update_rate", 30},
     {"enable_throttle", profile == 2},
     {"msgs_per_sec", 5.0},
     {"frame_id", "map"},
     {"child_frame_id", "base"}});
  auto node = std::make_shared<TopicRelayController>(options);
  auto peer = std::make_shared<wrapper::Node>("relay_peer");
  auto client = peer->create_client<Relay>("/relay/control");
  std::atomic<int> count{0}, last{-1};
  AUTOWARE_PUBLISHER_PTR(Value) values;
  AUTOWARE_SUBSCRIPTION_PTR(Value) value_sub;
  AUTOWARE_PUBLISHER_PTR(TF) transforms;
  AUTOWARE_SUBSCRIPTION_PTR(TF) transform_sub;
  if (transform) {
    transforms = peer->create_publisher<TF>(input, 1);
    transform_sub = peer->create_subscription<TF>(
      output, 10, [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(TF) & m) {
        last = m->transforms.at(0).transform.translation.x;
        ++count;
      });
  } else {
    values = peer->create_publisher<Value>(input, 1);
    value_sub = peer->create_subscription<Value>(
      output, 10, [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Value) & m) {
        last = m->data;
        ++count;
      });
  }
  auto publish = [&](int value, bool matches = true) {
    if (transform) {
      TF m;
      m.transforms.resize(1);
      auto & t = m.transforms.front();
      t.header.frame_id = "map";
      t.child_frame_id = matches ? "base" : "wrong";
      t.transform.rotation.w = 1;
      t.transform.translation.x = value;
      transforms->publish(m);
    } else {
      Value m;
      m.data = value;
      values->publish(m);
    }
  };
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(wait_until([&] {
      return client->service_is_ready() && (transform ? transforms->get_subscription_count() > 0
                                                      : values->get_subscription_count() > 0);
    }));
    if (transform) {
      publish(1, false);
      std::this_thread::sleep_for(100ms);
      EXPECT_EQ(count, 0);
    }
    if (profile == 2) std::this_thread::sleep_for(250ms);
    publish(42);
    ASSERT_TRUE(wait_until([&] { return last == 42; }));
    if (profile == 1) {
      const int before = count;
      ASSERT_TRUE(wait_until([&] { return count > before + 1; }));
      EXPECT_EQ(last, 42);
      publish(43);
      ASSERT_TRUE(wait_until([&] { return last == 43; }));
      return;
    }
    if (profile == 2) {
      const int before = count;
      for (int i = 0; i < 20; ++i) {
        publish(50 + i);
        std::this_thread::sleep_for(5ms);
      }
      EXPECT_LT(count - before, 5);
      std::this_thread::sleep_for(250ms);
      publish(77);
      ASSERT_TRUE(wait_until([&] { return last == 77; }));
      return;
    }
    auto control = [&](bool on) {
      auto req = std::make_shared<Relay::Request>();
      req->relay_on = on;
      auto response = client->async_send_request(req);
      EXPECT_TRUE(wait_until([&] { return response.wait_for(0s) == std::future_status::ready; }));
      EXPECT_TRUE(response.get()->status.success);
    };
    control(false);
    const int before = count;
    publish(99);
    std::this_thread::sleep_for(150ms);
    EXPECT_EQ(count, before);
    control(true);
    publish(43);
    ASSERT_TRUE(wait_until([&] { return last == 43; }));
  });
}
INSTANTIATE_TEST_SUITE_P(Profiles, RelayController, ::testing::Values(0, 1, 2, 3));
TEST(RelayConfiguration, RejectsNonpositiveThrottleRate)
{
  EXPECT_THROW(
    TopicRelayController(
      rclcpp::NodeOptions().parameter_overrides(
        {{"topic", "/invalid/in"},
         {"remap_topic", "/invalid/out"},
         {"enable_relay_control", false},
         {"enable_keep_publishing", false},
         {"enable_throttle", true},
         {"msgs_per_sec", 0.0}})),
    std::invalid_argument);
}
