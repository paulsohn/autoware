// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#ifndef BAZEL_TESTS_SYSTEM_SAFETY_RUNTIME_HPP_
#define BAZEL_TESTS_SYSTEM_SAFETY_RUNTIME_HPP_
#include <agnocast/node/agnocast_only_callback_isolated_executor.hpp>
#include <autoware/agnocast_wrapper/node.hpp>

#include <chrono>
#include <memory>
#include <thread>
#include <vector>
namespace bazel_system_tests
{
namespace wrapper = autoware::agnocast_wrapper;
using namespace std::chrono_literals;
template <class Predicate>
bool wait_until(Predicate ready, std::chrono::milliseconds timeout = 5s)
{
  const auto deadline = std::chrono::steady_clock::now() + timeout;
  do {
    if (ready()) return true;
    std::this_thread::sleep_for(10ms);
  } while (std::chrono::steady_clock::now() < deadline);
  return ready();
}
template <class Body>
void run_nodes(const std::vector<std::shared_ptr<wrapper::Node>> & nodes, Body body)
{
  auto run = [&](auto & executor) {
    std::thread spin([&] { executor.spin(); });
    try {
      body();
    } catch (...) {
      executor.cancel();
      spin.join();
      throw;
    }
    executor.cancel();
    spin.join();
  };
  if (wrapper::use_agnocast()) {
    agnocast::AgnocastOnlyCallbackIsolatedExecutor executor;
    for (const auto & node : nodes) executor.add_node(node->get_agnocast_node());
    run(executor);
  } else {
    rclcpp::executors::MultiThreadedExecutor executor(rclcpp::ExecutorOptions(), 4);
    for (const auto & node : nodes) executor.add_node(node->get_rclcpp_node());
    run(executor);
  }
}
}  // namespace bazel_system_tests
#endif
