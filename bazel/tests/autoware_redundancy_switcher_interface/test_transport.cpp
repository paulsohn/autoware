// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <agnocast/node/agnocast_only_single_threaded_executor.hpp>
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <autoware/agnocast_wrapper/node.hpp>
#include <class_loader/class_loader.hpp>
#include <rclcpp/parameter_map.hpp>
#include <rclcpp_components/node_factory.hpp>

#include <std_srvs/srv/set_bool.hpp>
#include <tier4_system_msgs/msg/active_control_unit.hpp>
#include <tier4_system_msgs/srv/reset_redundancy_switcher.hpp>

#include <gtest/gtest.h>

#include <atomic>
#include <chrono>
#include <thread>

namespace wrapper = autoware::agnocast_wrapper;
using namespace std::chrono_literals;
std::string component_path;
TEST(RedundancyInterface, IndexedAdapterLatchedUnitsAndServices)
{
  using Units = tier4_system_msgs::msg::ActiveControlUnit;
  using Set = std_srvs::srv::SetBool;
  using Reset = tier4_system_msgs::srv::ResetRedundancySwitcher;
  auto loader = std::make_shared<class_loader::ClassLoader>(component_path);
  auto factory = loader->createInstance<rclcpp_components::NodeFactory>(
    "rclcpp_components::NodeFactoryTemplate<autoware::redundancy_switcher::"
    "RedundancySwitcherInterface>");
  const auto share =
    ament_index_cpp::get_package_share_directory("autoware_redundancy_switcher_interface");
  std::vector<rclcpp::Parameter> parameters;
  for (const auto & [name, values] :
       rclcpp::parameter_map_from_yaml_file(share + "/config/default.param.yaml")) {
    (void)name;
    for (const auto & p : values)
      parameters.push_back(
        p.get_name() == "switcher_plugin"
          ? rclcpp::Parameter("switcher_plugin", "bazel_tests::StableAdapter")
          : p);
  }
  parameters.emplace_back("is_main_ecu", true);
  auto instance =
    factory->create_node_instance(rclcpp::NodeOptions().parameter_overrides(parameters));
  auto node = std::static_pointer_cast<wrapper::Node>(instance.get_node_instance());
  auto peer = std::make_shared<wrapper::Node>("redundancy_interface_peer");
  const std::string prefix = "/redundancy_switcher_interface/";
  std::atomic<int> units_received{0};
  auto units = peer->create_subscription<Units>(
    prefix + "output/active_control_unit", rclcpp::QoS(1).transient_local(),
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Units) & value) {
      EXPECT_EQ(value->ids, (std::vector<uint8_t>{0, 2}));
      ++units_received;
    });
  auto initialize = peer->create_client<Set>(prefix + "set_initializing");
  auto reset = peer->create_client<Reset>(prefix + "service/reset");
  auto wait = [](auto condition) {
    const auto end = std::chrono::steady_clock::now() + 5s;
    do {
      if (condition()) return true;
      std::this_thread::sleep_for(10ms);
    } while (std::chrono::steady_clock::now() < end);
    return condition();
  };
  auto exercise = [&] {
    ASSERT_TRUE(wait([&] {
      return units_received > 0 && initialize->service_is_ready() && reset->service_is_ready();
    }));
    for (bool initializing : {false, true}) {
      auto request = std::make_shared<Set::Request>();
      request->data = initializing;
      auto response = initialize->async_send_request(request);
      ASSERT_TRUE(wait([&] { return response.wait_for(0s) == std::future_status::ready; }));
      EXPECT_TRUE(response.get()->success);
    }
    auto response = reset->async_send_request(std::make_shared<Reset::Request>());
    ASSERT_TRUE(wait([&] { return response.wait_for(0s) == std::future_status::ready; }));
    EXPECT_TRUE(response.get()->status.success);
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
