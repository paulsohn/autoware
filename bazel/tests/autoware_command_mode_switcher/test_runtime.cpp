// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <autoware_command_mode_switcher/command_plugin.hpp>
#include <autoware_command_mode_types/modes.hpp>
#include <autoware_command_mode_types/sources.hpp>
#include <class_loader/class_loader.hpp>
#include <pluginlib/class_loader.hpp>
#include <rclcpp/parameter_map.hpp>
#include <rclcpp_components/node_factory.hpp>

#include <autoware_vehicle_msgs/msg/control_mode_report.hpp>
#include <autoware_vehicle_msgs/srv/control_mode_command.hpp>
#include <tier4_external_api_msgs/msg/election_status.hpp>
#include <tier4_system_msgs/msg/command_filter_status.hpp>
#include <tier4_system_msgs/msg/command_mode_request.hpp>
#include <tier4_system_msgs/msg/command_mode_status.hpp>
#include <tier4_system_msgs/msg/command_source_status.hpp>
#include <tier4_system_msgs/srv/select_command_source.hpp>

#include <gtest/gtest.h>

#include <algorithm>
#include <chrono>
#include <functional>
#include <map>
#include <memory>
#include <thread>

namespace sw = autoware::command_mode_switcher;
namespace modes = autoware::command_mode_types::modes;
namespace sources = autoware::command_mode_types::sources;
using namespace std::chrono_literals;
std::string component_path;

TEST(SwitcherApi, DefaultSourceStateAndParameterNamespace)
{
  pluginlib::ClassLoader<sw::CommandPlugin> loader(
    "autoware_command_mode_switcher", "autoware::command_mode_switcher::CommandPlugin");
  auto plugin = loader.createSharedInstance("bazel_tests::Stop");
  plugin->set_plugin_name("test_stop");
  EXPECT_EQ(plugin->expand_param("rate"), "plugin_parameters.test_stop.rate");
  EXPECT_TRUE(plugin->update_source_state(true).enabled);
  EXPECT_FALSE(plugin->update_source_state(true).disabled);
  EXPECT_FALSE(plugin->update_source_state(false).enabled);
  EXPECT_TRUE(plugin->update_source_state(false).disabled);
  EXPECT_EQ(plugin->update_mrm_state(), sw::MrmState::Normal);
  EXPECT_TRUE(plugin->get_transition_completed());
}

TEST(SwitcherNode, SelectionFilteringVehicleRequestsAndNetworkRecovery)
{
  using Status = tier4_system_msgs::msg::CommandModeStatus;
  using Request = tier4_system_msgs::msg::CommandModeRequest;
  using Select = tier4_system_msgs::srv::SelectCommandSource;
  using Source = tier4_system_msgs::msg::CommandSourceStatus;
  using Filter = tier4_system_msgs::msg::CommandFilterStatus;
  using Control = autoware_vehicle_msgs::msg::ControlModeReport;
  using Change = autoware_vehicle_msgs::srv::ControlModeCommand;
  using Election = tier4_external_api_msgs::msg::ElectionStatus;
  auto loader = std::make_shared<class_loader::ClassLoader>(component_path);
  auto factory = loader->createInstance<rclcpp_components::NodeFactory>(
    "rclcpp_components::NodeFactoryTemplate<autoware::command_mode_switcher::CommandModeSwitcher>");
  const auto share = ament_index_cpp::get_package_share_directory("autoware_command_mode_switcher");
  std::map<std::string, rclcpp::Parameter> values;
  for (const auto & [name, parameters] :
       rclcpp::parameter_map_from_yaml_file(share + "/config/default.param.yaml")) {
    (void)name;
    for (const auto & p : parameters) values.insert_or_assign(p.get_name(), p);
  }
  for (const auto & p :
       {rclcpp::Parameter("update_rate", 100.0), rclcpp::Parameter("multiple_ecu_enabled", true),
        rclcpp::Parameter("multiple_ecu_identifier", int64_t(Election::MAIN_ECU)),
        rclcpp::Parameter(
          "plugins", std::vector<std::string>{
                       "no_such_switcher", "bazel_tests::Stop", "bazel_tests::Stop",
                       "bazel_tests::Autonomous"})}) {
    values.insert_or_assign(p.get_name(), p);
  }
  std::vector<rclcpp::Parameter> parameters;
  for (const auto & [name, p] : values) {
    (void)name;
    parameters.push_back(p);
  }
  auto instance =
    factory->create_node_instance(rclcpp::NodeOptions().parameter_overrides(parameters));
  auto peer = std::make_shared<rclcpp::Node>("switcher_peer");
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(instance.get_node_base_interface());
  executor.add_node(peer);
  const std::string prefix = "/command_mode_switcher/";
  auto request = peer->create_publisher<Request>(prefix + "command_mode/request", 1);
  auto source =
    peer->create_publisher<Source>(prefix + "source/status", rclcpp::QoS(1).transient_local());
  auto filter =
    peer->create_publisher<Filter>(prefix + "filter/status", rclcpp::QoS(1).transient_local());
  auto control = peer->create_publisher<Control>(prefix + "control_mode/report", 1);
  auto election = peer->create_publisher<Election>(prefix + "election/status", 1);
  Status latest;
  int outputs = 0, source_requests = 0, vehicle_requests = 0;
  uint16_t selected_source = sources::unknown;
  uint8_t control_mode = Control::MANUAL;
  uint8_t election_path = Election::MAIN_ECU_TO_MAIN_VCU;
  bool filtering = false;
  std::vector<bool> filter_requests;
  auto statuses = peer->create_subscription<Status>(
    prefix + "command_mode/status", rclcpp::QoS(1).transient_local(), [&](const Status & s) {
      latest = s;
      ++outputs;
    });
  auto vehicle = peer->create_service<Change>(
    prefix + "control_mode/request",
    [&](Change::Request::SharedPtr req, Change::Response::SharedPtr res) {
      ++vehicle_requests;
      control_mode = req->mode;
      res->success = true;
    });
  auto publish = [&] {
    Source s;
    s.stamp = peer->now();
    s.source = selected_source;
    source->publish(s);
    Filter f;
    f.stamp = peer->now();
    f.filter = filtering;
    filter->publish(f);
    Control c;
    c.stamp = peer->now();
    c.mode = control_mode;
    control->publish(c);
    Election e;
    e.stamp = peer->now();
    e.node_state = Election::ELECTION_COMPLETED;
    e.path_info = election_path;
    election->publish(e);
  };
  auto wait = [&](const std::function<bool()> & condition) {
    const auto deadline = std::chrono::steady_clock::now() + 4s;
    do {
      publish();
      executor.spin_some();
      if (condition()) return true;
      std::this_thread::sleep_for(5ms);
    } while (std::chrono::steady_clock::now() < deadline);
    return condition();
  };
  auto status = [&](uint16_t mode) {
    const auto it = std::find_if(
      latest.items.begin(), latest.items.end(), [&](const auto & s) { return s.mode == mode; });
    if (it == latest.items.end()) throw std::runtime_error("missing command-mode status");
    return *it;
  };
  ASSERT_TRUE(wait([&] {
    return outputs > 0 && latest.items.size() == 2 && status(modes::stop).network_selected;
  }));
  EXPECT_FALSE(status(modes::stop).request);
  Request req;
  req.vehicle = Request::AUTOWARE;
  for (uint16_t mode : {uint16_t(65535), modes::autonomous, modes::stop}) {
    tier4_system_msgs::msg::CommandModeRequestItem item;
    item.mode = mode;
    req.items.push_back(item);
  }
  req.stamp = peer->now();
  request->publish(req);
  ASSERT_TRUE(wait([&] { return status(modes::autonomous).request; }));
  EXPECT_EQ(source_requests, 0);
  EXPECT_FALSE(status(modes::autonomous).command_selected);
  auto select = peer->create_service<Select>(
    prefix + "source/select", [&](Select::Request::SharedPtr r, Select::Response::SharedPtr res) {
      ++source_requests;
      selected_source = r->source;
      filtering = r->transition;
      filter_requests.push_back(r->transition);
      res->status.success = true;
    });
  ASSERT_TRUE(wait([&] {
    const auto s = status(modes::autonomous);
    return s.command_selected && s.vehicle_selected && s.command_exclusive && !s.transition;
  }));
  EXPECT_GE(source_requests, 2);
  EXPECT_GT(vehicle_requests, 0);
  EXPECT_EQ(selected_source, sources::main);
  EXPECT_NE(std::find(filter_requests.begin(), filter_requests.end(), true), filter_requests.end());
  EXPECT_NE(
    std::find(filter_requests.begin(), filter_requests.end(), false), filter_requests.end());
  EXPECT_FALSE(status(modes::stop).request);
  election_path = Election::SUB_ECU_TO_MAIN_VCU;
  ASSERT_TRUE(wait([&] { return !status(modes::autonomous).network_selected; }));
  election_path = Election::MAIN_ECU_TO_MAIN_VCU;
  ASSERT_TRUE(wait([&] { return status(modes::autonomous).network_selected; }));
  req.items.clear();
  req.vehicle = Request::MANUAL;
  request->publish(req);
  ASSERT_TRUE(wait([&] {
    return control_mode == Control::MANUAL && !status(modes::autonomous).vehicle_selected;
  }));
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
