// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <autoware_command_mode_decider/status.hpp>
#include <autoware_command_mode_types/modes.hpp>
#include <class_loader/class_loader.hpp>
#include <rclcpp/parameter_map.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rclcpp_components/node_factory.hpp>

#include <autoware_adapi_v1_msgs/msg/operation_mode_state.hpp>
#include <autoware_system_msgs/srv/change_autoware_control.hpp>
#include <autoware_system_msgs/srv/change_operation_mode.hpp>
#include <autoware_vehicle_msgs/msg/control_mode_report.hpp>
#include <tier4_system_msgs/msg/command_mode_request.hpp>
#include <tier4_system_msgs/msg/command_mode_status.hpp>
#include <tier4_system_msgs/msg/mode_change_available.hpp>

#include <gtest/gtest.h>

#include <chrono>
#include <functional>
#include <future>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace decider = autoware::command_mode_decider;
namespace modes = autoware::command_mode_types::modes;
using namespace std::chrono_literals;
std::string component_path;

TEST(DeciderStatus, ReadinessCompletionAndUnknownModes)
{
  decider::CommandModeStatusTable table;
  table.init({modes::stop, modes::autonomous});
  EXPECT_FALSE(table.ready());
  EXPECT_EQ(table.get(65535).mode(), modes::unknown);
  decider::StatusMessage item;
  item.mode = modes::stop;
  item.network_selected = true;
  item.command_selected = true;
  item.command_exclusive = true;
  const rclcpp::Time stamp(1000000000LL, RCL_ROS_TIME);
  EXPECT_TRUE(table.set(item, stamp));
  EXPECT_TRUE(table.get(modes::stop).is_network_ready());
  EXPECT_FALSE(table.get(modes::stop).is_vehicle_ready());
  item.vehicle_selected = true;
  item.transition = true;
  table.set(item, stamp);
  EXPECT_TRUE(table.get(modes::stop).is_vehicle_ready());
  EXPECT_FALSE(table.get(modes::stop).is_completed());
  item.transition = false;
  table.set(item, stamp);
  EXPECT_TRUE(table.get(modes::stop).is_completed());
  EXPECT_FALSE(table.set(item, stamp));
  item.mode = modes::autonomous;
  table.set(item, stamp);
  EXPECT_TRUE(table.ready());
  item.mode = 65535;
  EXPECT_FALSE(table.set(item, stamp));
}

TEST(DeciderStatus, AvailabilityExpiryBoundaryAndRecovery)
{
  decider::CommandModeStatusTable table;
  table.init({modes::autonomous});
  const rclcpp::Time stamp(1000000000LL, RCL_ROS_TIME);
  decider::StatusMessage status;
  status.mode = modes::autonomous;
  table.set(status, stamp);
  decider::AvailabilityMessage available;
  available.mode = modes::autonomous;
  available.available = true;
  table.set(available, stamp);
  EXPECT_TRUE(table.available(modes::autonomous, true));
  EXPECT_FALSE(table.available(modes::autonomous, false));
  table.set(modes::autonomous, true, stamp);
  EXPECT_TRUE(table.available(modes::autonomous, false));
  table.check_timeout(rclcpp::Time(2000000000LL, RCL_ROS_TIME));
  EXPECT_TRUE(table.ready());
  EXPECT_TRUE(table.available(modes::autonomous, false));
  table.check_timeout(rclcpp::Time(2000000001LL, RCL_ROS_TIME));
  EXPECT_FALSE(table.ready());
  EXPECT_FALSE(table.available(modes::autonomous, true));
  const rclcpp::Time refreshed(2000000001LL, RCL_ROS_TIME);
  table.set(status, refreshed);
  table.set(available, refreshed);
  table.set(modes::autonomous, true, refreshed);
  table.check_timeout(refreshed);
  EXPECT_TRUE(table.ready());
  EXPECT_TRUE(table.available(modes::autonomous, false));
}

class DeciderNode : public ::testing::Test
{
protected:
  std::shared_ptr<class_loader::ClassLoader> loader;
  std::shared_ptr<rclcpp_components::NodeFactory> factory;
  void SetUp() override
  {
    loader = std::make_shared<class_loader::ClassLoader>(component_path);
    factory = loader->createInstance<rclcpp_components::NodeFactory>(
      "rclcpp_components::NodeFactoryTemplate<autoware::command_mode_decider::"
      "CommandModeDeciderBase>");
  }
  rclcpp::NodeOptions options(std::string plugin = "bazel_tests::Decider", bool manual = false)
  {
    const auto share =
      ament_index_cpp::get_package_share_directory("autoware_command_mode_decider");
    std::map<std::string, rclcpp::Parameter> values;
    for (const auto & [name, parameters] :
         rclcpp::parameter_map_from_yaml_file((share + "/config/default.param.yaml").c_str())) {
      (void)name;
      for (const auto & p : parameters) values.insert_or_assign(p.get_name(), p);
    }
    for (const auto & p :
         {rclcpp::Parameter("plugin_name", plugin), rclcpp::Parameter("update_rate", 100.0),
          rclcpp::Parameter("transition_timeout", 0.2), rclcpp::Parameter("request_timeout", 0.05),
          rclcpp::Parameter(
            "command_modes", std::vector<int64_t>{modes::manual, modes::stop, modes::autonomous}),
          rclcpp::Parameter(
            "initial_operation_mode", int64_t(manual ? modes::manual : modes::stop))}) {
      values.insert_or_assign(p.get_name(), p);
    }
    std::vector<rclcpp::Parameter> parameters;
    for (const auto & [name, value] : values) {
      (void)name;
      parameters.push_back(value);
    }
    return rclcpp::NodeOptions().parameter_overrides(parameters);
  }
};

TEST_F(DeciderNode, RejectsUnknownPluginAndManualInitialOperationMode)
{
  EXPECT_THROW(factory->create_node_instance(options("no_such_decider")), std::invalid_argument);
  EXPECT_THROW(
    factory->create_node_instance(options("bazel_tests::Decider", true)), std::invalid_argument);
}

TEST_F(DeciderNode, ServicesRetryRollbackDriverOverrideAndRecovery)
{
  using State = autoware_adapi_v1_msgs::msg::OperationModeState;
  using ChangeMode = autoware_system_msgs::srv::ChangeOperationMode;
  using ChangeControl = autoware_system_msgs::srv::ChangeAutowareControl;
  using Control = autoware_vehicle_msgs::msg::ControlModeReport;
  using Status = tier4_system_msgs::msg::CommandModeStatus;
  using Availability = tier4_system_msgs::msg::CommandModeAvailability;
  using Request = tier4_system_msgs::msg::CommandModeRequest;
  using Available = tier4_system_msgs::msg::ModeChangeAvailable;
  auto instance = factory->create_node_instance(options());
  auto peer = std::make_shared<rclcpp::Node>("decider_peer");
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(instance.get_node_base_interface());
  executor.add_node(peer);
  const std::string prefix = "/command_mode_decider/";
  auto status = peer->create_publisher<Status>(
    prefix + "command_mode/status", rclcpp::QoS(50).transient_local());
  auto availability = peer->create_publisher<Availability>(prefix + "command_mode/availability", 1);
  auto transition =
    peer->create_publisher<Available>(prefix + "command_mode/transition/available", 1);
  auto control = peer->create_publisher<Control>(prefix + "control_mode/report", 1);
  auto change = peer->create_client<ChangeMode>(prefix + "operation_mode/change_operation_mode");
  auto enable =
    peer->create_client<ChangeControl>(prefix + "operation_mode/change_autoware_control");
  State latest;
  int outputs = 0, autonomous_requests = 0;
  uint8_t vehicle_request = Request::NONE;
  auto states = peer->create_subscription<State>(
    prefix + "operation_mode/state", rclcpp::QoS(1).transient_local(), [&](const State & s) {
      latest = s;
      ++outputs;
    });
  auto requests =
    peer->create_subscription<Request>(prefix + "command_mode/request", 10, [&](const Request & r) {
      for (const auto & item : r.items)
        if (item.mode == modes::autonomous) ++autonomous_requests;
      if (r.vehicle != Request::NONE) vehicle_request = r.vehicle;
    });
  bool feed = false, autonomous_available = true;
  uint16_t selected = modes::stop;
  uint8_t control_mode = Control::AUTONOMOUS;
  auto publish = [&] {
    if (!feed) return;
    Status s;
    Availability a;
    s.stamp = a.stamp = peer->now();
    for (uint16_t mode : {modes::stop, modes::autonomous}) {
      decider::StatusMessage item;
      item.mode = mode;
      item.request = mode == selected;
      item.network_selected = item.command_selected = item.command_exclusive = mode == selected;
      item.vehicle_selected = mode == selected && control_mode == Control::AUTONOMOUS;
      s.items.push_back(item);
      decider::AvailabilityMessage flag;
      flag.mode = mode;
      flag.available = mode != modes::autonomous || autonomous_available;
      a.items.push_back(flag);
    }
    status->publish(s);
    availability->publish(a);
    Available available;
    available.stamp = peer->now();
    available.available = true;
    transition->publish(available);
    Control c;
    c.stamp = peer->now();
    c.mode = control_mode;
    control->publish(c);
  };
  auto wait = [&](const std::function<bool()> & condition) {
    const auto deadline = std::chrono::steady_clock::now() + 3s;
    do {
      publish();
      executor.spin_some();
      if (condition()) return true;
      std::this_thread::sleep_for(5ms);
    } while (std::chrono::steady_clock::now() < deadline);
    return condition();
  };
  ASSERT_TRUE(wait([&] { return change->service_is_ready() && enable->service_is_ready(); }));
  auto set_mode = [&](uint8_t mode) {
    auto request = std::make_shared<ChangeMode::Request>();
    request->mode = mode;
    auto future = change->async_send_request(request);
    if (!wait([&] { return future.wait_for(0s) == std::future_status::ready; }))
      throw std::runtime_error("mode service response timed out");
    return future.get()->status.success;
  };
  EXPECT_FALSE(set_mode(ChangeMode::Request::AUTONOMOUS));
  feed = true;
  ASSERT_TRUE(
    wait([&] { return outputs > 0 && latest.mode == State::STOP && !latest.is_in_transition; }));
  EXPECT_FALSE(set_mode(255));
  autonomous_available = false;
  const int previous_outputs = outputs;
  ASSERT_TRUE(
    wait([&] { return outputs > previous_outputs && !latest.is_autonomous_mode_available; }));
  EXPECT_FALSE(set_mode(ChangeMode::Request::AUTONOMOUS));
  autonomous_available = true;
  ASSERT_TRUE(wait([&] { return latest.is_autonomous_mode_available; }));
  ASSERT_TRUE(set_mode(ChangeMode::Request::AUTONOMOUS));
  ASSERT_TRUE(wait([&] { return latest.is_in_transition && autonomous_requests >= 2; }));
  ASSERT_TRUE(wait([&] { return !latest.is_in_transition && latest.mode == State::STOP; }));
  ASSERT_TRUE(set_mode(ChangeMode::Request::AUTONOMOUS));
  selected = modes::autonomous;
  ASSERT_TRUE(wait([&] { return latest.mode == State::AUTONOMOUS && !latest.is_in_transition; }));
  control_mode = Control::MANUAL;
  ASSERT_TRUE(
    wait([&] { return !latest.is_autoware_control_enabled && !latest.is_in_transition; }));
  auto request = std::make_shared<ChangeControl::Request>();
  request->autoware_control = true;
  auto future = enable->async_send_request(request);
  ASSERT_TRUE(wait([&] { return future.wait_for(0s) == std::future_status::ready; }));
  EXPECT_TRUE(future.get()->status.success);
  ASSERT_TRUE(wait([&] { return vehicle_request == Request::AUTOWARE; }));
  control_mode = Control::AUTONOMOUS;
  ASSERT_TRUE(wait([&] { return latest.is_autoware_control_enabled && !latest.is_in_transition; }));
  request = std::make_shared<ChangeControl::Request>();
  request->autoware_control = false;
  future = enable->async_send_request(request);
  ASSERT_TRUE(wait([&] { return future.wait_for(0s) == std::future_status::ready; }));
  EXPECT_TRUE(future.get()->status.success);
  ASSERT_TRUE(wait([&] { return vehicle_request == Request::MANUAL; }));
}

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  if (argc != 2) return 2;
  component_path = argv[1];
  rclcpp::init(0, nullptr);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
