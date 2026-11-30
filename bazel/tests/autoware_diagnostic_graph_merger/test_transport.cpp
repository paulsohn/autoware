// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/system_safety/runtime/runtime.hpp"

#include <merge.hpp>

#include <gtest/gtest.h>

#include <atomic>
#include <mutex>
using namespace bazel_system_tests;
using Struct = tier4_system_msgs::msg::DiagGraphStruct;
using Status = tier4_system_msgs::msg::DiagGraphStatus;
TEST(DiagnosticGraphMerger, OffsetsIdMatchingRestartAndLatchedTopology)
{
  auto node = std::make_shared<autoware::diagnostic_graph_merger::MergeNode>(
    rclcpp::NodeOptions().parameter_overrides({{"rate", 25.0}}));
  auto peer = std::make_shared<wrapper::Node>("graph_merger_peer");
  const std::string p = "/diagnostic_graph_merger/";
  auto a = peer->create_publisher<Struct>(p + "input1/struct", rclcpp::QoS(1).transient_local());
  auto b = peer->create_publisher<Struct>(p + "input2/struct", rclcpp::QoS(1).transient_local());
  auto sa = peer->create_publisher<Status>(p + "input1/status", 5);
  auto sb = peer->create_publisher<Status>(p + "input2/status", 5);
  std::atomic<int> structs{0}, statuses{0}, late_count{0};
  std::mutex mutex;
  Struct last_struct;
  Status last_status;
  auto out = peer->create_subscription<Struct>(
    p + "output/struct", rclcpp::QoS(1).transient_local(),
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Struct) & m) {
      std::lock_guard lock(mutex);
      last_struct = *m;
      ++structs;
    });
  auto out_status = peer->create_subscription<Status>(
    p + "output/status", 5, [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Status) & m) {
      std::lock_guard lock(mutex);
      last_status = *m;
      ++statuses;
    });
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(wait_until([&] {
      return a->get_subscription_count() && b->get_subscription_count() &&
             sa->get_subscription_count() && sb->get_subscription_count();
    }));
    Struct first;
    first.id = "A";
    first.nodes.resize(2);
    first.nodes[0].path = "/a/0";
    first.nodes[1].path = "/a/1";
    first.diags.resize(1);
    first.diags[0].parent = 1;
    first.links.resize(1);
    first.links[0].parent = 0;
    first.links[0].child = 1;
    Struct second;
    second.id = "B";
    second.nodes.resize(1);
    second.nodes[0].path = "/b/0";
    second.diags.resize(1);
    second.diags[0].parent = 0;
    second.links.resize(1);
    second.links[0].parent = 0;
    second.links[0].child = 0;
    Status as;
    as.id = "A";
    as.nodes.resize(2);
    as.nodes[0].level = 1;
    as.nodes[1].level = 2;
    as.diags.resize(1);
    as.diags[0].level = 2;
    Status bs;
    bs.id = "B";
    bs.nodes.resize(1);
    bs.nodes[0].level = 0;
    bs.diags.resize(1);
    bs.diags[0].level = 1;
    a->publish(first);
    sa->publish(as);
    sb->publish(bs);
    std::this_thread::sleep_for(150ms);
    EXPECT_EQ(structs, 0);
    EXPECT_EQ(statuses, 0);
    b->publish(second);
    ASSERT_TRUE(wait_until([&] { return structs > 0 && statuses > 0; }));
    {
      std::lock_guard lock(mutex);
      EXPECT_EQ(last_struct.id, "A+B");
      ASSERT_EQ(last_struct.nodes.size(), 3U);
      ASSERT_EQ(last_struct.diags.size(), 2U);
      ASSERT_EQ(last_struct.links.size(), 2U);
      EXPECT_EQ(last_struct.nodes[2].path, "/b/0");
      EXPECT_EQ(last_struct.diags[1].parent, 2U);
      EXPECT_EQ(last_struct.links[1].parent, 2U);
      EXPECT_EQ(last_struct.links[1].child, 2U);
      ASSERT_EQ(last_status.nodes.size(), 3U);
      ASSERT_EQ(last_status.diags.size(), 2U);
      EXPECT_EQ(last_status.nodes[0].level, 1);
      EXPECT_EQ(last_status.nodes[1].level, 2);
      EXPECT_EQ(last_status.nodes[2].level, 0);
      EXPECT_EQ(last_status.diags[1].level, 1);
    }
    first.id = "A2";
    a->publish(first);
    std::this_thread::sleep_for(100ms);
    const int before = statuses;
    std::this_thread::sleep_for(150ms);
    EXPECT_EQ(statuses, before);
    as.id = "wrong";
    sa->publish(as);
    std::this_thread::sleep_for(100ms);
    EXPECT_EQ(statuses, before);
    as.id = "A2";
    sa->publish(as);
    ASSERT_TRUE(wait_until([&] {
      std::lock_guard lock(mutex);
      return last_status.id == "A2+B";
    }));
    auto late = peer->create_subscription<Struct>(
      p + "output/struct", rclcpp::QoS(1).transient_local(),
      [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Struct) & m) {
        EXPECT_EQ(m->id, "A2+B");
        ++late_count;
      });
    ASSERT_TRUE(wait_until([&] { return late_count > 0; }));
  });
}
