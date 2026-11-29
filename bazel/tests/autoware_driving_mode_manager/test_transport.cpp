// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <agnocast/node/agnocast_only_single_threaded_executor.hpp>
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <autoware/agnocast_wrapper/node.hpp>
#include <class_loader/class_loader.hpp>
#include <rclcpp/parameter_map.hpp>
#include <rclcpp_components/node_factory.hpp>

#include <autoware_adapi_v1_msgs/msg/operation_mode_state.hpp>
#include <autoware_system_msgs/srv/change_operation_mode.hpp>
#include <autoware_vehicle_msgs/msg/control_mode_report.hpp>
#include <autoware_vehicle_msgs/srv/control_mode_command.hpp>
#include <tier4_system_msgs/msg/command_filter_status.hpp>
#include <tier4_system_msgs/msg/command_source_status.hpp>
#include <tier4_system_msgs/msg/driving_mode_flag.hpp>
#include <tier4_system_msgs/msg/driving_mode_request.hpp>
#include <tier4_system_msgs/msg/trajectory_source_status.hpp>
#include <tier4_system_msgs/srv/change_command_filter.hpp>
#include <tier4_system_msgs/srv/change_command_source.hpp>
#include <tier4_system_msgs/srv/change_mrm_request.hpp>
#include <tier4_system_msgs/srv/change_trajectory_source.hpp>

#include <gtest/gtest.h>

#include <atomic>
#include <chrono>
#include <thread>

namespace wrapper = autoware::agnocast_wrapper;
using namespace std::chrono_literals;
std::string component_path;

TEST(DrivingModeTransport, ReadinessModeTransitionAndMrmRequest)
{
  using Mode = autoware_adapi_v1_msgs::msg::OperationModeState;
  using ChangeMode = autoware_system_msgs::srv::ChangeOperationMode;
  using MrmRequest = tier4_system_msgs::srv::ChangeMrmRequest;
  using Flag = tier4_system_msgs::msg::DrivingModeFlag;
  using Source = tier4_system_msgs::msg::CommandSourceStatus;
  using Trajectory = tier4_system_msgs::msg::TrajectorySourceStatus;
  using Filter = tier4_system_msgs::msg::CommandFilterStatus;
  using Control = autoware_vehicle_msgs::msg::ControlModeReport;
  using CommandChange = tier4_system_msgs::srv::ChangeCommandSource;
  using TrajectoryChange = tier4_system_msgs::srv::ChangeTrajectorySource;
  using FilterChange = tier4_system_msgs::srv::ChangeCommandFilter;
  using VehicleChange = autoware_vehicle_msgs::srv::ControlModeCommand;
  using Requested = tier4_system_msgs::msg::DrivingModeRequest;
  auto loader = std::make_shared<class_loader::ClassLoader>(component_path);
  auto factory = loader->createInstance<rclcpp_components::NodeFactory>(
    "rclcpp_components::NodeFactoryTemplate<autoware::driving_mode_manager::DrivingModeManager>");
  std::vector<rclcpp::Parameter> parameters;
  const auto share = ament_index_cpp::get_package_share_directory("autoware_driving_mode_manager");
  for (const auto & [name, values] :
       rclcpp::parameter_map_from_yaml_file(share + "/config/driving_mode_manager.param.yaml")) {
    (void)name;
    parameters.insert(parameters.end(), values.begin(), values.end());
  }
  auto instance =
    factory->create_node_instance(rclcpp::NodeOptions().parameter_overrides(parameters));
  auto node = std::static_pointer_cast<wrapper::Node>(instance.get_node_instance());
  auto peer = std::make_shared<wrapper::Node>("driving_mode_peer");
  const std::string prefix = "/driving_mode_manager/";
  auto available = peer->create_publisher<Flag>(prefix + "system/driving_mode/available", 10);
  auto active = peer->create_publisher<Flag>(prefix + "system/driving_mode/active", 10);
  auto stable = peer->create_publisher<Flag>(prefix + "system/driving_mode/stable", 10);
  auto continuable = peer->create_publisher<Flag>(prefix + "system/driving_mode/continuable", 10);
  auto source = peer->create_publisher<Source>(
    prefix + "command/source/status", rclcpp::QoS(1).transient_local());
  auto trajectory = peer->create_publisher<Trajectory>(
    prefix + "trajectory/source/status", rclcpp::QoS(1).transient_local());
  auto filter = peer->create_publisher<Filter>(
    prefix + "command/filter/status", rclcpp::QoS(1).transient_local());
  auto control = peer->create_publisher<Control>(prefix + "vehicle/control_mode/report", 1);
  auto mode_client = peer->create_client<ChangeMode>(prefix + "system/change_operation_mode");
  auto mrm_client = peer->create_client<MrmRequest>(prefix + "system/change_mrm_request");
  std::atomic<uint32_t> command_source{11}, trajectory_source{101}, requested_mode{0};
  std::atomic<uint8_t> vehicle_mode{Control::AUTONOMOUS}, output_mode{Mode::UNKNOWN};
  std::atomic<bool> filtering{false}, transitioning{true}, autonomous_available{false};
  std::atomic<int> outputs{0};
  auto mode_sub = peer->create_subscription<Mode>(
    prefix + "system/operation_mode_state", rclcpp::QoS(1).transient_local(),
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Mode) & msg) {
      output_mode = msg->mode;
      transitioning = msg->is_in_transition;
      autonomous_available = msg->is_autonomous_mode_available;
      ++outputs;
    });
  auto requested_sub = peer->create_subscription<Requested>(
    prefix + "system/driving_mode/request", 10,
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Requested) & msg) { requested_mode = msg->mode; });
  auto command_service = peer->create_service<CommandChange>(
    prefix + "command/source/change", [&](
                                        const AUTOWARE_SERVER_REQUEST_PTR(CommandChange) & req,
                                        AUTOWARE_SERVER_RESPONSE_PTR(CommandChange) res) {
      command_source = req->source;
      res->status.success = true;
    });
  auto trajectory_service = peer->create_service<TrajectoryChange>(
    prefix + "trajectory/source/change",
    [&](
      const AUTOWARE_SERVER_REQUEST_PTR(TrajectoryChange) & req,
      AUTOWARE_SERVER_RESPONSE_PTR(TrajectoryChange) res) {
      trajectory_source = req->source;
      res->status.success = true;
    });
  auto filter_service = peer->create_service<FilterChange>(
    prefix + "command/filter/change", [&](
                                        const AUTOWARE_SERVER_REQUEST_PTR(FilterChange) & req,
                                        AUTOWARE_SERVER_RESPONSE_PTR(FilterChange) res) {
      filtering = req->filter;
      res->status.success = true;
    });
  auto vehicle_service = peer->create_service<VehicleChange>(
    prefix + "vehicle/control_mode/command",
    [&](
      const AUTOWARE_SERVER_REQUEST_PTR(VehicleChange) & req,
      AUTOWARE_SERVER_RESPONSE_PTR(VehicleChange) res) {
      vehicle_mode = req->mode;
      res->success = true;
    });
  auto send = [](auto & pub, const auto & value) {
    auto msg = ALLOCATE_OUTPUT_MESSAGE_UNIQUE(pub);
    *msg = value;
    pub->publish(std::move(msg));
  };
  auto publish = [&] {
    Flag flags;
    flags.stamp = peer->now();
    for (uint32_t mode : {1001, 1002, 1003, 1004, 2001, 2002}) {
      tier4_system_msgs::msg::DrivingModeFlagItem item;
      item.mode = mode;
      item.flag = true;
      flags.items.push_back(item);
    }
    send(available, flags);
    send(active, flags);
    send(stable, flags);
    send(continuable, flags);
    Source s;
    s.stamp = peer->now();
    s.source = command_source;
    send(source, s);
    Trajectory t;
    t.stamp = peer->now();
    t.source = trajectory_source;
    send(trajectory, t);
    Filter f;
    f.stamp = peer->now();
    f.filter = filtering;
    send(filter, f);
    Control c;
    c.stamp = peer->now();
    c.mode = vehicle_mode;
    send(control, c);
  };
  auto wait = [&](auto condition, bool feed = true) {
    const auto deadline = std::chrono::steady_clock::now() + 8s;
    do {
      if (condition()) return true;
      if (feed) publish();
      std::this_thread::sleep_for(20ms);
    } while (std::chrono::steady_clock::now() < deadline);
    return condition();
  };
  auto exercise = [&] {
    ASSERT_TRUE(wait(
      [&] { return mode_client->service_is_ready() && mrm_client->service_is_ready(); }, false));
    auto request = std::make_shared<ChangeMode::Request>();
    request->mode = ChangeMode::Request::AUTONOMOUS;
    auto not_ready = mode_client->async_send_request(request);
    ASSERT_TRUE(wait([&] { return not_ready.wait_for(0s) == std::future_status::ready; }, false));
    EXPECT_FALSE(not_ready.get()->status.success);
    ASSERT_TRUE(wait([&] {
      return outputs > 0 && output_mode == Mode::STOP && !transitioning && autonomous_available;
    }));
    auto response = mode_client->async_send_request(request);
    ASSERT_TRUE(wait([&] { return response.wait_for(0s) == std::future_status::ready; }));
    ASSERT_TRUE(response.get()->status.success);
    ASSERT_TRUE(wait([&] {
      return output_mode == Mode::AUTONOMOUS && !transitioning && command_source == 12 &&
             requested_mode == 1002;
    }));
    auto mrm = std::make_shared<MrmRequest::Request>();
    mrm->strategy = MrmRequest::Request::BEHAVIOR;
    mrm->behavior = 2;
    auto mrm_response = mrm_client->async_send_request(mrm);
    ASSERT_TRUE(wait([&] { return mrm_response.wait_for(0s) == std::future_status::ready; }));
    EXPECT_TRUE(mrm_response.get()->status.success);
    ASSERT_TRUE(
      wait([&] { return requested_mode == 2001 && command_source == 21 && !transitioning; }));
  };
  auto run = [&](auto & executor) {
    std::thread thread([&] { executor.spin(); });
    exercise();
    executor.cancel();
    thread.join();
  };
  if (wrapper::use_agnocast()) {
    agnocast::AgnocastOnlySingleThreadedExecutor executor;
    executor.add_node(node->get_agnocast_node());
    executor.add_node(peer->get_agnocast_node());
    run(executor);
  } else {
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(node->get_rclcpp_node());
    executor.add_node(peer->get_rclcpp_node());
    run(executor);
  }
}

int main(int argc, char ** argv)
{
  component_path = argv[1];
  --argc;
  ++argv;
  ::testing::InitGoogleTest(&argc, argv);
  wrapper::init(argc, argv, true);
  const int result = RUN_ALL_TESTS();
  wrapper::shutdown();
  return result;
}
