// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/evaluator_runtime/runtime.hpp"

#include <autoware/scenario_simulator_v2_adapter/converter_node.hpp>
using namespace evaluator_tests;
using namespace autoware::scenario_simulator_v2_adapter;
TEST_F(RuntimeTest, DiagnosticTopicsNestedGroupsSeverityAndRecovery)
{
  auto node = std::make_shared<MetricConverter>(rclcpp::NodeOptions().parameter_overrides(
    {{"diagnostic_groups.leaf.output_topic_name", "/summary/leaf"},
     {"diagnostic_groups.leaf.aggregation_list",
      std::vector<std::string>{"/diagnostics/CPU/temperature"}},
     {"diagnostic_groups.parent.output_topic_name", "/summary/parent"},
     {"diagnostic_groups.parent.aggregation_list", std::vector<std::string>{"/summary/leaf"}},
     {"diagnostic_groups.invalid.output_topic_name", "/summary/invalid"}}));
  auto peer = std::make_shared<rclcpp::Node>("scenario_diagnostic_peer");
  auto input = peer->create_publisher<DiagnosticArray>("/diagnostics", 10);
  std::vector<UserDefinedValue> direct, leaf, parent;
  auto a = peer->create_subscription<UserDefinedValue>(
    "/diagnostics/CPU/temperature", 10, [&](const UserDefinedValue & m) { direct.push_back(m); });
  auto b = peer->create_subscription<UserDefinedValue>(
    "/summary/leaf", 10, [&](const UserDefinedValue & m) { leaf.push_back(m); });
  auto c = peer->create_subscription<UserDefinedValue>(
    "/summary/parent", 10, [&](const UserDefinedValue & m) { parent.push_back(m); });
  executor->add_node(node);
  executor->add_node(peer);
  ASSERT_TRUE(wait_until([&] { return input->get_subscription_count() > 0; }));
  DiagnosticArray msg;
  msg.status.resize(1);
  msg.status[0].name = "CPU: temperature!";
  for (int level : {DiagnosticStatus::ERROR, DiagnosticStatus::OK}) {
    msg.status[0].level = level;
    const auto wanted = std::to_string(level);
    ASSERT_TRUE(wait_until([&] {
      input->publish(msg);
      return !direct.empty() && !leaf.empty() && !parent.empty() && direct.back().value == wanted &&
             leaf.back().value == wanted && parent.back().value == wanted;
    }));
    EXPECT_EQ(direct.back().type.data, UserDefinedValueType::UNSIGNED_INT);
    EXPECT_EQ(leaf.back().type.data, UserDefinedValueType::UNSIGNED_INT);
    EXPECT_EQ(parent.back().type.data, UserDefinedValueType::UNSIGNED_INT);
  }
  Metric metric;
  metric.value = "3.125";
  EXPECT_EQ(node->createUserDefinedValue(metric).type.data, UserDefinedValueType::DOUBLE);
  EXPECT_EQ(node->createUserDefinedValue(metric).value, "3.125");
  EXPECT_EQ(peer->count_publishers("/summary/invalid"), 0U);
}
