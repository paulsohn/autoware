// Copyright 2026 TIER IV, Inc.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

#include "cuda_blackboard/cuda_blackboard_async_publisher.hpp"

#include <cie_config_msgs/msg/non_ros_thread_info.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rmw/rmw.h>

#include <gtest/gtest.h>

#include <chrono>
#include <cstring>
#include <future>
#include <memory>

namespace cuda_blackboard::test
{

TEST(StartWorkerThreadTest, AnnouncesNodeAtResolvedTopic)
{
  using Info = cie_config_msgs::msg::NonRosThreadInfo;
  rclcpp::init(0, nullptr);
  auto node = std::make_shared<rclcpp::Node>("pub_node", "/ns");
  std::promise<Info> announced;
  auto result = announced.get_future();
  auto listener = node->create_subscription<Info>(
    "/cie_thread_configurator/non_ros_thread_info", rclcpp::QoS(10).reliable(),
    [&](const Info & info) { announced.set_value(info); });
  std::promise<void> ran;
  detail::start_worker_thread(*node, "cloud", [&] { ran.set_value(); }).join();
  EXPECT_EQ(ran.get_future().wait_for(std::chrono::seconds(0)), std::future_status::ready);
  if (std::strcmp(rmw_get_implementation_identifier(), "rmw_agnocast") == 0) {
    const auto status = rclcpp::spin_until_future_complete(node, result, std::chrono::seconds(5));
    EXPECT_EQ(status, rclcpp::FutureReturnCode::SUCCESS);
    if (status == rclcpp::FutureReturnCode::SUCCESS) {
      const auto info = result.get();
      EXPECT_EQ(info.thread_name, "/ns/pub_node@/ns/cloud");
      EXPECT_GT(info.thread_id, 0);
    }
  }
  rclcpp::shutdown();
}

}  // namespace cuda_blackboard::test
