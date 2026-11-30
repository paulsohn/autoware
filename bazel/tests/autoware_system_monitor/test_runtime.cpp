// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <ament_index_cpp/get_package_prefix.hpp>
#include <ament_index_cpp/get_resource.hpp>
#include <class_loader/class_loader.hpp>
#include <rclcpp_components/node_factory.hpp>
#include <system_monitor/cpu_monitor/intel_cpu_monitor.hpp>
#include <system_monitor/mem_monitor/mem_monitor.hpp>
#include <system_monitor/net_monitor/net_monitor.hpp>

#include <diagnostic_msgs/msg/diagnostic_array.hpp>
#include <tier4_external_api_msgs/msg/cpu_usage.hpp>
#include <tier4_external_api_msgs/msg/gpu_status.hpp>
#include <tier4_external_api_msgs/msg/memory_status.hpp>
#include <tier4_external_api_msgs/msg/network_status.hpp>

#include <gtest/gtest.h>
#include <nvml.h>

#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <thread>

namespace
{
using namespace std::chrono_literals;
std::string prefix;

TEST(SystemMonitor, LoadsAllEightIndexedFactories)
{
  std::string record;
  ASSERT_TRUE(
    ament_index_cpp::get_resource("rclcpp_components", "autoware_system_monitor", record));
  std::istringstream records(record);
  std::string line;
  std::set<std::string> classes;
  while (std::getline(records, line)) {
    if (line.empty()) continue;
    const auto separator = line.find(';');
    ASSERT_NE(separator, std::string::npos) << line;
    const auto name = line.substr(0, separator);
    const auto library = std::filesystem::path(prefix) / line.substr(separator + 1);
    ASSERT_TRUE(std::filesystem::is_regular_file(library)) << library;
    class_loader::ClassLoader loader(library.string());
    const auto factory_name = "rclcpp_components::NodeFactoryTemplate<" + name + ">";
    auto factory = loader.createInstance<rclcpp_components::NodeFactory>(factory_name);
    ASSERT_NE(factory, nullptr) << name;
    classes.insert(name);
  }
  EXPECT_EQ(
    classes, (std::set<std::string>{
               "CPUMonitor", "HddMonitor", "MemMonitor", "NetMonitor", "NTPMonitor",
               "ProcessMonitor", "GPUMonitor", "VoltageMonitor"}));
}

TEST(SystemMonitor, PublishesCpuMemoryNetworkAndDiagnostics)
{
  auto cpu = std::make_shared<CPUMonitor>(rclcpp::NodeOptions());
  auto memory = std::make_shared<MemMonitor>(rclcpp::NodeOptions());
  auto network = std::make_shared<NetMonitor>(rclcpp::NodeOptions().parameter_overrides(
    {{"enable_traffic_monitor", false}, {"devices", std::vector<std::string>{"*"}}}));
  auto peer = std::make_shared<rclcpp::Node>("monitor_status_peer");
  bool cpu_received = false, memory_received = false, network_received = false;
  bool memory_diagnostic = false;
  auto qos = rclcpp::QoS(1).transient_local();
  auto cpu_sub = peer->create_subscription<tier4_external_api_msgs::msg::CpuUsage>(
    "/cpu_monitor/cpu_usage", qos, [&](const tier4_external_api_msgs::msg::CpuUsage & msg) {
      if (msg.cpus.empty() || msg.all.status == tier4_external_api_msgs::msg::CpuStatus::STALE)
        return;
      EXPECT_TRUE(std::isfinite(msg.all.total));
      EXPECT_GE(msg.all.total, 0.0);
      EXPECT_LE(msg.all.total, 100.01);
      cpu_received = true;
    });
  auto memory_sub = peer->create_subscription<tier4_external_api_msgs::msg::MemoryStatus>(
    "/mem_monitor/memory_status", qos, [&](const tier4_external_api_msgs::msg::MemoryStatus & msg) {
      EXPECT_FALSE(msg.hostname.empty());
      EXPECT_TRUE(std::isfinite(msg.usage));
      EXPECT_GE(msg.usage, 0.0);
      EXPECT_LE(msg.usage, 100.01);
      memory_received = true;
    });
  auto net_sub = peer->create_subscription<tier4_external_api_msgs::msg::NetworkStatus>(
    "/net_monitor/network_status", qos,
    [&](const tier4_external_api_msgs::msg::NetworkStatus & msg) {
      EXPECT_FALSE(msg.hostname.empty());
      network_received = !msg.interfaces.empty();
    });
  auto diagnostics = peer->create_subscription<diagnostic_msgs::msg::DiagnosticArray>(
    "/diagnostics", 10, [&](const diagnostic_msgs::msg::DiagnosticArray & msg) {
      for (const auto & status : msg.status)
        if (status.name.find("Memory Usage") != std::string::npos && status.message != "free error")
          for (const auto & value : status.values)
            if (value.key == "Mem: total") memory_diagnostic = true;
    });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(cpu);
  executor.add_node(memory);
  executor.add_node(network);
  executor.add_node(peer);
  const auto deadline = std::chrono::steady_clock::now() + 15s;
  while (!(cpu_received && memory_received && network_received && memory_diagnostic) &&
         std::chrono::steady_clock::now() < deadline) {
    cpu->update();
    memory->update();
    executor.spin_some();
    std::this_thread::sleep_for(100ms);
  }
  EXPECT_TRUE(cpu_received);
  EXPECT_TRUE(memory_received);
  EXPECT_TRUE(network_received);
  EXPECT_TRUE(memory_diagnostic);
}

TEST(SystemMonitor, RealNvmlDeviceAndGpuComponentPublishStatus)
{
  ASSERT_EQ(nvmlInit_v2(), NVML_SUCCESS) << "The test environment must expose the NVIDIA driver";
  unsigned int count = 0;
  const auto result = nvmlDeviceGetCount_v2(&count);
  nvmlShutdown();
  ASSERT_EQ(result, NVML_SUCCESS);
  ASSERT_GT(count, 0U);
  class_loader::ClassLoader loader(prefix + "/lib/libgpu_monitor_lib.so");
  auto factory = loader.createInstance<rclcpp_components::NodeFactory>(
    "rclcpp_components::NodeFactoryTemplate<GPUMonitor>");
  auto instance = factory->create_node_instance(rclcpp::NodeOptions());
  auto peer = std::make_shared<rclcpp::Node>("gpu_status_peer");
  bool received = false;
  auto subscription = peer->create_subscription<tier4_external_api_msgs::msg::GpuStatus>(
    "/gpu_monitor/gpu_status", rclcpp::QoS(1).transient_local(),
    [&](const tier4_external_api_msgs::msg::GpuStatus & msg) {
      if (msg.gpus.empty()) return;
      EXPECT_FALSE(msg.hostname.empty());
      EXPECT_EQ(msg.gpus.size(), count);
      for (const auto & gpu : msg.gpus) {
        EXPECT_FALSE(gpu.name.empty());
        EXPECT_TRUE(std::isfinite(gpu.usage));
        EXPECT_GE(gpu.usage, 0.0);
        EXPECT_LE(gpu.usage, 100.01);
        EXPECT_GT(gpu.temperature, 0U);
      }
      received = true;
    });
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(instance.get_node_base_interface());
  executor.add_node(peer);
  const auto deadline = std::chrono::steady_clock::now() + 10s;
  while (!received && std::chrono::steady_clock::now() < deadline) {
    executor.spin_some();
    std::this_thread::sleep_for(50ms);
  }
  EXPECT_TRUE(received);
}
}  // namespace

int main(int argc, char ** argv)
{
  prefix = std::filesystem::absolute(ament_index_cpp::get_package_prefix("autoware_system_monitor"))
             .string();
  const auto sdk = prefix + "/lib/autoware_system_monitor/linux_tools";
  const auto path = sdk + "/bin:" + (std::getenv("PATH") ? std::getenv("PATH") : "/usr/bin:/bin");
  const auto libraries = prefix + "/lib:" + sdk + "/payload/lib/x86_64-linux-gnu:" + sdk +
                         "/payload/usr/lib/x86_64-linux-gnu";
  setenv("PATH", path.c_str(), 1);
  setenv("LD_LIBRARY_PATH", libraries.c_str(), 1);
  setenv("AMENT_PREFIX_PATH", prefix.c_str(), 1);
  setenv("LC_ALL", "C", 1);
  ::testing::InitGoogleTest(&argc, argv);
  rclcpp::init(argc, argv);
  const int status = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return status;
}
