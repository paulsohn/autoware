// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "pointcloud_based_occupancy_grid_map_node.hpp"

#include <agnocast/node/agnocast_only_single_threaded_executor.hpp>
#include <ament_index_cpp/get_package_share_directory.hpp>

#include <sensor_msgs/point_cloud2_iterator.hpp>

#include <gtest/gtest.h>

#include <chrono>
#include <future>
#include <thread>

namespace wrapper = autoware::agnocast_wrapper;
using Cloud = sensor_msgs::msg::PointCloud2;
using Grid = nav_msgs::msg::OccupancyGrid;
using namespace std::chrono_literals;

TEST(PointcloudOccupancy, PublishesGpuMapThroughSelectedTransport)
{
  const auto share =
    ament_index_cpp::get_package_share_directory("autoware_probabilistic_occupancy_grid_map");
  rclcpp::NodeOptions options;
  options.arguments(
    {"--ros-args", "--params-file",
     share + "/config/pointcloud_based_occupancy_grid_map.param.yaml", "--params-file",
     share + "/config/binary_bayes_filter_updater.param.yaml", "-r",
     "~/input/raw_pointcloud:=/occupancy_transport/raw", "-r",
     "~/input/obstacle_pointcloud:=/occupancy_transport/obstacle", "-r",
     "~/output/occupancy_grid_map:=/occupancy_transport/map"});
  options.append_parameter_override("map_frame", "base_link");
  options.append_parameter_override("updater_type", "binary_bayes_filter");
  options.append_parameter_override("map_length", 20.0);
  auto node =
    std::make_shared<autoware::occupancy_grid_map::PointcloudBasedOccupancyGridMapNode>(options);
  auto peer = std::make_shared<wrapper::Node>("occupancy_transport_peer");
  auto raw = peer->create_publisher<Cloud>("/occupancy_transport/raw", rclcpp::SensorDataQoS());
  auto obstacle =
    peer->create_publisher<Cloud>("/occupancy_transport/obstacle", rclcpp::SensorDataQoS());
  std::promise<Grid> received;
  auto result = received.get_future();
  bool delivered = false;
  auto sub = peer->create_subscription<Grid>(
    "/occupancy_transport/map", rclcpp::QoS(1),
    [&](const AUTOWARE_MESSAGE_CONST_SHARED_PTR(Grid) & map) {
      if (!delivered) {
        delivered = true;
        received.set_value(*map);
      }
    });
  Cloud input;
  input.header.frame_id = "base_link";
  input.header.stamp.sec = 42;
  sensor_msgs::PointCloud2Modifier modifier(input);
  modifier.setPointCloud2FieldsByString(1, "xyz");
  modifier.resize(1);
  sensor_msgs::PointCloud2Iterator<float> x(input, "x"), y(input, "y"), z(input, "z");
  *x = 4.F;
  *y = 0.F;
  *z = 0.5F;
  auto exchange = [&](auto & executor) {
    std::jthread spinning([&] { executor.spin(); });
    const auto deadline = std::chrono::steady_clock::now() + 15s;
    while (result.wait_for(0s) != std::future_status::ready &&
           std::chrono::steady_clock::now() < deadline) {
      raw->publish(input);
      obstacle->publish(input);
      std::this_thread::sleep_for(100ms);
    }
    executor.cancel();
  };
  if (wrapper::use_agnocast()) {
    EXPECT_FALSE(rclcpp::ok());
    agnocast::AgnocastOnlySingleThreadedExecutor executor;
    executor.add_node(node->get_agnocast_node());
    executor.add_node(peer->get_agnocast_node());
    exchange(executor);
  } else {
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(node->get_rclcpp_node());
    executor.add_node(peer->get_rclcpp_node());
    exchange(executor);
  }
  ASSERT_EQ(result.wait_for(0s), std::future_status::ready);
  const auto map = result.get();
  EXPECT_EQ(map.header, input.header);
  EXPECT_EQ(map.info.width, 40U);
  EXPECT_EQ(map.info.height, 40U);
  EXPECT_FLOAT_EQ(map.info.resolution, 0.5F);
  ASSERT_EQ(map.data.size(), 1600U);
  const int mx = (4.0 - map.info.origin.position.x) / map.info.resolution;
  const int my = (0.0 - map.info.origin.position.y) / map.info.resolution;
  EXPECT_GT(map.data.at(my * map.info.width + mx), 50);
  EXPECT_EQ(cudaDeviceSynchronize(), cudaSuccess);
}

int main(int argc, char ** argv)
{
  testing::InitGoogleTest(&argc, argv);
  wrapper::init(argc, argv, true);
  const int result = RUN_ALL_TESTS();
  wrapper::shutdown();
  return result;
}
