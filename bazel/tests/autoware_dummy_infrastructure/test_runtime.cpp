// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/evaluator_runtime/runtime.hpp"

#include <autoware/dummy_infrastructure/dummy_infrastructure_node.hpp>
using namespace evaluator_tests;
using namespace autoware::dummy_infrastructure;
class Infrastructure : public RuntimeTest
{
protected:
  std::shared_ptr<DummyInfrastructureNode> node;
  std::shared_ptr<rclcpp::Node> peer;
  rclcpp::Publisher<InfrastructureCommandArray>::SharedPtr commands;
  rclcpp::Publisher<PlanningFactorArray>::SharedPtr factors;
  rclcpp::Publisher<Odometry>::SharedPtr odometry;
  rclcpp::Subscription<VirtualTrafficLightStateArray>::SharedPtr output;
  VirtualTrafficLightStateArray last;
  size_t count = 0;
  void SetUp() override
  {
    RuntimeTest::SetUp();
    node = std::make_shared<DummyInfrastructureNode>(rclcpp::NodeOptions().parameter_overrides(
      {{"update_rate_hz", 50.0},
       {"use_first_command", false},
       {"use_command_state", false},
       {"instrument_id", "signal"},
       {"approval", false},
       {"is_finalized", false}}));
    peer = std::make_shared<rclcpp::Node>("infrastructure_peer");
    commands = peer->create_publisher<InfrastructureCommandArray>(
      "/dummy_infrastructure/input/command_array", 1);
    factors = peer->create_publisher<PlanningFactorArray>(
      "/dummy_infrastructure/input/planning_factors", 1);
    odometry = peer->create_publisher<Odometry>("/dummy_infrastructure/input/odometry", 1);
    output = peer->create_subscription<VirtualTrafficLightStateArray>(
      "/dummy_infrastructure/output/state_array", 1,
      [&](const VirtualTrafficLightStateArray & msg) {
        last = msg;
        ++count;
      });
    executor->add_node(node);
    executor->add_node(peer);
    ASSERT_TRUE(wait_until([&] {
      return commands->get_subscription_count() && factors->get_subscription_count() &&
             odometry->get_subscription_count() && output->get_publisher_count();
    }));
  }
  void TearDown() override
  {
    executor->remove_node(peer);
    executor->remove_node(node);
    output.reset();
    commands.reset();
    factors.reset();
    odometry.reset();
    peer.reset();
    node.reset();
    RuntimeTest::TearDown();
  }
  template <class Predicate>
  bool send(
    const InfrastructureCommandArray & c, const PlanningFactorArray & f, const Odometry & o,
    Predicate expected)
  {
    const auto before = count;
    // Let multiple polling/timer cycles consume the new input before checking state.
    const auto settle = std::chrono::steady_clock::now() + 100ms;
    return wait_until([&] {
      commands->publish(c);
      factors->publish(f);
      odometry->publish(o);
      return std::chrono::steady_clock::now() >= settle && count > before && expected();
    });
  }
};
TEST_F(Infrastructure, ReadinessFallbackSelectionAndParameterUpdates)
{
  EXPECT_FALSE(wait_until([&] { return count > 0; }, 150ms));
  InfrastructureCommandArray c;
  PlanningFactorArray f;
  Odometry o;
  ASSERT_TRUE(
    send(c, f, o, [&] { return last.states.size() == 1 && last.states[0].id == "signal"; }));
  EXPECT_EQ(last.states[0].type, "dummy_infrastructure");
  EXPECT_FALSE(last.states[0].approval);
  ASSERT_TRUE(
    node->set_parameters_atomically({{"approval", true}, {"is_finalized", true}}).successful);
  c.commands.resize(2);
  c.commands[0].id = "other";
  c.commands[1].id = "signal";
  c.commands[1].type = "roadside";
  ASSERT_TRUE(send(c, f, o, [&] {
    return last.states.size() == 1 && last.states[0].id == "signal" &&
           last.states[0].type == "roadside" && last.states[0].approval &&
           last.states[0].is_finalized;
  }));
  ASSERT_TRUE(node->set_parameters_atomically({{"use_first_command", true}}).successful);
  ASSERT_TRUE(
    send(c, f, o, [&] { return last.states.size() == 1 && last.states[0].id == "other"; }));
  ASSERT_TRUE(
    node
      ->set_parameters_atomically(
        {{"use_first_command", false}, {"use_command_state", true}, {"instrument_id", "absent"}})
      .successful);
  c.commands[0].state = InfrastructureCommand::REQUESTING;
  c.commands[1].state = 0;
  ASSERT_TRUE(
    send(c, f, o, [&] { return last.states.size() == 1 && last.states[0].id == "other"; }));
}
TEST_F(Infrastructure, AutomaticApprovalRequiresStopAndProximityAndRetainsApprovedIds)
{
  ASSERT_TRUE(
    node->set_parameters_atomically({{"auto_approval_mode", true}, {"use_first_command", true}})
      .successful);
  InfrastructureCommandArray c;
  c.commands.resize(1);
  c.commands[0].id = "first";
  PlanningFactorArray f;
  f.factors.resize(1);
  f.factors[0].module = "virtual_traffic_light";
  f.factors[0].control_points.resize(1);
  f.factors[0].control_points[0].distance = 0.5;
  Odometry o;
  o.twist.twist.linear.x = 1.0;
  ASSERT_TRUE(send(c, f, o, [&] {
    return last.states.size() == 1 && last.states[0].id == "first" && !last.states[0].approval;
  }));
  o.twist.twist.linear.x = 0.0;
  f.factors[0].control_points[0].distance = 5.0;
  ASSERT_TRUE(send(c, f, o, [&] { return !last.states[0].approval; }));
  f.factors[0].control_points[0].distance = 0.5;
  ASSERT_TRUE(
    send(c, f, o, [&] { return last.states[0].approval && last.states[0].is_finalized; }));
  o.twist.twist.linear.x = 2.0;
  f.factors.clear();
  ASSERT_TRUE(
    send(c, f, o, [&] { return last.states[0].approval && last.states[0].is_finalized; }));
  c.commands[0].id = "second";
  ASSERT_TRUE(send(c, f, o, [&] {
    return last.states[0].id == "second" && !last.states[0].approval &&
           !last.states[0].is_finalized;
  }));
}
