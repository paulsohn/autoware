// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#ifndef BAZEL_TESTS_EVALUATOR_RUNTIME_HPP_
#define BAZEL_TESTS_EVALUATOR_RUNTIME_HPP_
#include <rclcpp/rclcpp.hpp>

#include <gtest/gtest.h>

#include <chrono>
#include <memory>
#include <thread>
namespace evaluator_tests
{
using namespace std::chrono_literals;
class RuntimeTest : public testing::Test
{
protected:
  void SetUp() override
  {
    rclcpp::init(0, nullptr);
    executor = std::make_unique<rclcpp::executors::SingleThreadedExecutor>();
  }
  void TearDown() override
  {
    executor.reset();
    rclcpp::shutdown();
  }
  std::unique_ptr<rclcpp::executors::SingleThreadedExecutor> executor;
  template <class Predicate>
  bool wait_until(Predicate ready, std::chrono::milliseconds timeout = 5s)
  {
    const auto deadline = std::chrono::steady_clock::now() + timeout;
    do {
      executor->spin_some();
      if (ready()) return true;
      std::this_thread::sleep_for(10ms);
    } while (std::chrono::steady_clock::now() < deadline);
    executor->spin_some();
    return ready();
  }
};
}  // namespace evaluator_tests
#endif
