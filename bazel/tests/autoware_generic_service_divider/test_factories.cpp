// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <class_loader/class_loader.hpp>
#include <generic_service_divider/service_divider_plugin_base.hpp>
#include <generic_service_divider/service_typesupport_helpers.hpp>
#include <pluginlib/class_loader.hpp>
#include <rclcpp_components/node_factory.hpp>

#include <diagnostic_msgs/msg/diagnostic_array.hpp>

#include <gtest/gtest.h>

#include <chrono>
#include <thread>
std::string component_path;
TEST(ServiceDivider, EveryIndexedPluginAndItsRuntimeTypesupport)
{
  pluginlib::ClassLoader<generic_service_divider::ServiceDividerPluginBase> loader(
    "autoware_generic_service_divider", "generic_service_divider::ServiceDividerPluginBase");
  auto names = loader.getDeclaredClasses();
  ASSERT_EQ(names.size(), 8U);
  for (size_t i = 0; i < names.size(); ++i) {
    SCOPED_TRACE(names[i]);
    auto node = std::make_shared<rclcpp::Node>("divider_factory_" + std::to_string(i));
    auto plugin = loader.createSharedInstance(names[i]);
    plugin->initialize(node);
    EXPECT_FALSE(plugin->input_service_name().empty());
    EXPECT_TRUE(plugin->output_services().empty());
    auto [library, members] = generic_service_divider::get_service_members(plugin->service_type());
    EXPECT_NE(members, nullptr);
    auto response = plugin->create_error_response("injected");
    EXPECT_FALSE(plugin->is_response_success(response.get()));
  }
}
TEST(ServiceDivider, ComponentReportsEmptyConfiguration)
{
  auto loader = std::make_shared<class_loader::ClassLoader>(component_path);
  auto factory = loader->createInstance<rclcpp_components::NodeFactory>(
    "rclcpp_components::NodeFactoryTemplate<generic_service_divider::GenericServiceDividerNode>");
  auto instance = factory->create_node_instance(rclcpp::NodeOptions());
  auto peer = std::make_shared<rclcpp::Node>("divider_diagnostic_peer");
  bool received = false;
  auto sub = peer->create_subscription<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics", 10, [&](const diagnostic_msgs::msg::DiagnosticArray & m) {
      for (const auto & s : m.status)
        if (s.message == "No plugins configured") received = true;
    });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(instance.get_node_base_interface());
  executor.add_node(peer);
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(5);
  while (!received && std::chrono::steady_clock::now() < deadline) {
    executor.spin_some();
    std::this_thread::sleep_for(std::chrono::milliseconds(10));
  }
  EXPECT_TRUE(received);
}
int main(int argc, char ** argv)
{
  component_path = argv[1];
  --argc;
  ++argv;
  ::testing::InitGoogleTest(&argc, argv);
  rclcpp::init(argc, argv);
  int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
