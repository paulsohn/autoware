// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <agnocast/node/agnocast_only_single_threaded_executor.hpp>
#include <autoware/agnocast_wrapper/node.hpp>
#include <class_loader/class_loader.hpp>
#include <rclcpp_components/node_factory.hpp>

#include <autoware_adapi_v1_msgs/msg/mrm_state.hpp>
#include <tier4_system_msgs/msg/active_control_unit.hpp>
#include <tier4_system_msgs/msg/diag_graph_status.hpp>
#include <tier4_system_msgs/msg/diag_graph_struct.hpp>

#include <gtest/gtest.h>

#include <atomic>
#include <chrono>
#include <thread>

namespace wrapper = autoware::agnocast_wrapper;
using namespace std::chrono_literals;
std::string component_path;
class AdapiForwarding : public ::testing::TestWithParam<bool>
{
};
TEST_P(AdapiForwarding, SelectionSuppressionBufferingAndRecovery)
{
  using Mrm = autoware_adapi_v1_msgs::msg::MrmState;
  using Units = tier4_system_msgs::msg::ActiveControlUnit;
  using Status = tier4_system_msgs::msg::DiagGraphStatus;
  using Struct = tier4_system_msgs::msg::DiagGraphStruct;
  const bool main = GetParam();
  auto loader = std::make_shared<class_loader::ClassLoader>(component_path);
  auto factory = loader->createInstance<rclcpp_components::NodeFactory>(
    "rclcpp_components::NodeFactoryTemplate<autoware::redundancy_adapi_switcher::"
    "RedundancyAdapiSwitcher>");
  auto options = rclcpp::NodeOptions().parameter_overrides(
    {rclcpp::Parameter("is_main_ecu", main), rclcpp::Parameter("main_ecu_id", 0),
     rclcpp::Parameter("sub_ecu_id", 1)});
  const std::string ns = main ? "/main_case" : "/sub_case";
  options.arguments({"--ros-args", "-r", "__ns:=" + ns});
  auto instance = factory->create_node_instance(options);
  auto node = std::static_pointer_cast<wrapper::Node>(instance.get_node_instance());
  auto peer = std::make_shared<wrapper::Node>(main ? "main_peer" : "sub_peer");
  const std::string prefix = ns + "/redundancy_adapi_switcher/";
  const auto qos = rclcpp::QoS(5);
  auto units = peer->create_publisher<Units>(
    prefix + "input/active_control_unit", rclcpp::QoS(1).transient_local());
  auto mrms = peer->create_publisher<Mrm>(prefix + "input/mrm_state", qos);
  auto statuses = peer->create_publisher<Status>(prefix + "input/diag/status", qos);
  auto structures =
    peer->create_publisher<Struct>(prefix + "input/diag/struct", rclcpp::QoS(1).transient_local());
  std::atomic<int> mrm_count{0}, status_count{0}, struct_count{0};
  std::atomic<int> last_state{0};
  auto mrm_sub = peer->create_subscription<Mrm>(
    prefix + "output/mrm_state", qos, [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Mrm) & value) {
      last_state = value->state;
      ++mrm_count;
    });
  auto status_sub = peer->create_subscription<Status>(
    prefix + "output/diag/status", qos,
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Status) & value) {
      EXPECT_EQ(value->id, "graph");
      ++status_count;
    });
  auto struct_sub = peer->create_subscription<Struct>(
    prefix + "output/diag/struct", rclcpp::QoS(1).transient_local(),
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Struct) & value) {
      EXPECT_EQ(value->id, "graph");
      ++struct_count;
    });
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
      return units->get_subscription_count() && mrms->get_subscription_count() &&
             statuses->get_subscription_count() && structures->get_subscription_count();
    }));
    auto select = [&](std::vector<uint8_t> ids) {
      Units u;
      u.ids = std::move(ids);
      units->publish(u);
      std::this_thread::sleep_for(100ms);
    };
    auto publish = [&] {
      Mrm m;
      m.state = Mrm::MRM_OPERATING;
      mrms->publish(m);
      Status s;
      s.id = "graph";
      statuses->publish(s);
    };
    auto blocked = [&] {
      const int m = mrm_count, s = status_count, g = struct_count;
      publish();
      std::this_thread::sleep_for(200ms);
      EXPECT_EQ(mrm_count, m);
      EXPECT_EQ(status_count, s);
      EXPECT_EQ(struct_count, g);
    };
    auto forwards = [&] {
      const int m = mrm_count, s = status_count;
      publish();
      ASSERT_TRUE(wait([&] { return mrm_count > m && status_count > s; }));
      EXPECT_EQ(last_state, Mrm::MRM_OPERATING);
    };
    const uint8_t self = main ? 0 : 1, other = main ? 1 : 0;
    select({self});
    Struct graph;
    graph.id = "graph";
    structures->publish(graph);
    std::this_thread::sleep_for(100ms);
    EXPECT_EQ(struct_count, 0);
    forwards();
    ASSERT_TRUE(wait([&] { return struct_count == 1; }));
    forwards();
    EXPECT_EQ(struct_count, 1);
    select({other});
    blocked();
    structures->publish(graph);
    std::this_thread::sleep_for(100ms);
    select({0, 1});
    blocked();
    select({self});
    forwards();
    ASSERT_TRUE(wait([&] { return struct_count == 2; }));
    select({0, 1});
    forwards();
    select({});
    blocked();
    select({99});
    blocked();
    select({self});
    forwards();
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
INSTANTIATE_TEST_SUITE_P(Ecus, AdapiForwarding, ::testing::Bool());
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
