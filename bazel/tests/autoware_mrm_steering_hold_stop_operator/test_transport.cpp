// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "bazel/tests/system_safety/runtime/runtime.hpp"

#include <mrm_steering_hold_stop_operator_node.hpp>

#include <gtest/gtest.h>

#include <atomic>
using namespace bazel_system_tests;
using namespace autoware::mrm_steering_hold_stop_operator;
TEST(SteeringStop, MirrorHeldAngleProfileChangeStaleCancellationAndRecovery)
{
  auto node =
    std::make_shared<MrmSteeringHoldStopOperator>(rclcpp::NodeOptions().parameter_overrides(
      {{"update_rate", 50.0},
       {"input_freshness_timeout", 0.2},
       {"low_speed_threshold", 1.0},
       {"profiles.moderate.target_acceleration", -3.0},
       {"profiles.moderate.target_jerk", -5.0},
       {"profiles.emergency.target_acceleration", -6.0},
       {"profiles.emergency.target_jerk", -20.0}}));
  auto peer = std::make_shared<wrapper::Node>("steering_stop_peer");
  const std::string p = "/mrm_steering_hold_stop_operator/";
  auto steering = peer->create_publisher<SteeringReport>(p + "input/steering_status", 1);
  auto odometry = peer->create_publisher<Odometry>(p + "input/kinematic_state", 1);
  auto acceleration =
    peer->create_publisher<AccelWithCovarianceStamped>(p + "input/acceleration", 1);
  auto trigger = peer->create_publisher<InLaneStopTrigger>(
    p + "input/trigger", rclcpp::QoS(1).transient_local());
  std::atomic<int> count{0};
  std::atomic<double> angle{0}, accel{0}, target_accel{0}, target_jerk{0};
  auto controls = peer->create_subscription<Control>(
    p + "output/control", 10, [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Control) & m) {
      angle = m->lateral.steering_tire_angle;
      accel = m->longitudinal.acceleration;
      ++count;
    });
  auto debug = peer->create_subscription<Float32MultiArrayStamped>(
    p + "debug/status", 10,
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Float32MultiArrayStamped) & m) {
      if (m->data.size() == 11) {
        target_accel = m->data[8];
        target_jerk = m->data[9];
      }
    });
  auto inputs = [&](float theta) {
    SteeringReport s;
    s.steering_tire_angle = theta;
    steering->publish(s);
    Odometry o;
    o.twist.twist.linear.x = 5;
    odometry->publish(o);
    AccelWithCovarianceStamped a;
    a.accel.accel.linear.x = 0.1;
    acceleration->publish(a);
  };
  run_nodes({node, peer}, [&] {
    ASSERT_TRUE(wait_until([&] {
      return steering->get_subscription_count() && odometry->get_subscription_count() &&
             acceleration->get_subscription_count() && trigger->get_subscription_count();
    }));
    EXPECT_EQ(count, 0);
    inputs(0.2);
    ASSERT_TRUE(wait_until([&] { return count > 0; }));
    EXPECT_NEAR(angle.load(), 0.2, 1e-5);
    EXPECT_DOUBLE_EQ(accel.load(), 0.0);
    InLaneStopTrigger t;
    t.trigger = true;
    t.profile = InLaneStopTrigger::PROFILE_MODERATE;
    trigger->publish(t);
    ASSERT_TRUE(wait_until([&] { return accel < 0; }));
    inputs(0.8);
    std::this_thread::sleep_for(100ms);
    EXPECT_NEAR(angle.load(), 0.2, 1e-5);
    t.profile = InLaneStopTrigger::PROFILE_EMERGENCY;
    trigger->publish(t);
    ASSERT_TRUE(wait_until([&] { return target_accel == -6 && target_jerk == -20; }));
    t.trigger = false;
    trigger->publish(t);
    std::this_thread::sleep_for(350ms);
    const int stopped = count;
    std::this_thread::sleep_for(150ms);
    EXPECT_EQ(count, stopped);
    inputs(0.8);
    ASSERT_TRUE(wait_until([&] { return count > stopped && std::abs(angle.load() - 0.8) < 1e-5; }));
  });
}
