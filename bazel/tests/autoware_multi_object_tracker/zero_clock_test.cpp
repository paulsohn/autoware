// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "processor/input_manager.hpp"

#include <rclcpp/rclcpp.hpp>

#include <gtest/gtest.h>

#include <cstdint>
#include <memory>

namespace tracker = autoware::multi_object_tracker;

class ZeroClock : public testing::Test
{
protected:
  void SetUp() override
  {
    rclcpp::init(0, nullptr);
    node = std::make_shared<rclcpp::Node>(
      "zero_clock_peer",
      rclcpp::NodeOptions().parameter_overrides({rclcpp::Parameter("use_sim_time", true)}));
    ASSERT_EQ(node->now().nanoseconds(), 0);
  }

  void TearDown() override
  {
    node.reset();
    rclcpp::shutdown();
  }

  tracker::InputManager manager()
  {
    tracker::InputManager result(nullptr, node->get_logger(), node->get_clock());
    tracker::types::InputChannel channel{};
    channel.index = 0;
    channel.is_enabled = true;
    channel.is_spawn_enabled = true;
    channel.long_name = "lidar";
    channel.short_name = "lid";
    result.init({channel});
    return result;
  }

  void push(tracker::InputManager & input, int32_t seconds, uint32_t nanos)
  {
    tracker::types::DynamicObjectList objects;
    objects.channel_index = 0;
    objects.header.stamp = rclcpp::Time(seconds, nanos, RCL_ROS_TIME);
    input.push(0, objects, {}, rclcpp::Time(seconds, nanos, RCL_ROS_TIME));
  }

  std::shared_ptr<rclcpp::Node> node;
};

TEST_F(ZeroClock, StartsBeforeClockAndExportsDuringFirstSecond)
{
  auto input = manager();
  tracker::types::ObjectsWithAssociationList output;
  EXPECT_FALSE(input.getObjects(node->now(), output));
  push(input, 0, 100000000);
  EXPECT_TRUE(input.getObjects(rclcpp::Time(0, 200000000, RCL_ROS_TIME), output));
  ASSERT_EQ(output.size(), 1U);
  EXPECT_EQ(output.front().getTimestamp(), rclcpp::Time(0, 100000000, RCL_ROS_TIME));
}

TEST_F(ZeroClock, HandlesEpochWindowAfterClockRewind)
{
  auto input = manager();
  tracker::types::ObjectsWithAssociationList output;
  push(input, 10, 0);
  ASSERT_TRUE(input.getObjects(rclcpp::Time(10, 100000000, RCL_ROS_TIME), output));
  EXPECT_NO_THROW(input.getObjects(rclcpp::Time(0, 0, RCL_ROS_TIME), output));
  push(input, 0, 100000000);
  EXPECT_TRUE(input.getObjects(rclcpp::Time(0, 200000000, RCL_ROS_TIME), output));
  ASSERT_EQ(output.size(), 1U);
  EXPECT_EQ(output.front().getTimestamp(), rclcpp::Time(0, 100000000, RCL_ROS_TIME));
}
