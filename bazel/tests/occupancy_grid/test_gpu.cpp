// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <autoware/probabilistic_occupancy_grid_map/costmap_2d/occupancy_grid_map_fixed.hpp>
#include <autoware/probabilistic_occupancy_grid_map/costmap_2d/occupancy_grid_map_projective.hpp>
#include <autoware/probabilistic_occupancy_grid_map/updater/binary_bayes_filter_updater.hpp>
#include <autoware/probabilistic_occupancy_grid_map/updater/log_odds_bayes_filter_updater.hpp>

#include <sensor_msgs/point_cloud2_iterator.hpp>

#include <gtest/gtest.h>

#include <algorithm>
#include <array>
#include <memory>
#include <vector>

namespace ogm = autoware::occupancy_grid_map;
namespace cm = ogm::costmap_2d;

class CudaOccupancy : public testing::Test
{
protected:
  void SetUp() override
  {
    int count = 0;
    ASSERT_EQ(cudaGetDeviceCount(&count), cudaSuccess);
    ASSERT_GT(count, 0);
    ASSERT_EQ(cudaStreamCreate(&stream), cudaSuccess);
  }
  void TearDown() override
  {
    EXPECT_EQ(cudaStreamSynchronize(stream), cudaSuccess);
    EXPECT_EQ(cudaGetLastError(), cudaSuccess);
    EXPECT_EQ(cudaStreamDestroy(stream), cudaSuccess);
  }
  cudaStream_t stream{};
};

TEST_F(CudaOccupancy, FixedAndProjectiveMapsLocateObstaclesAndFreeSpace)
{
  rclcpp::NodeOptions options;
  options.parameter_overrides(
    {{"OccupancyGridMapFixedBlindSpot.distance_margin", 1.0},
     {"OccupancyGridMapProjectiveBlindSpot.projection_dz_threshold", 0.01},
     {"OccupancyGridMapProjectiveBlindSpot.obstacle_separation_threshold", 1.0}});
  auto parameters = std::make_shared<rclcpp::Node>("cuda_map_parameters", options);
  auto cloud = std::make_shared<sensor_msgs::msg::PointCloud2>();
  sensor_msgs::PointCloud2Modifier modifier(*cloud);
  modifier.setPointCloud2FieldsByString(1, "xyz");
  modifier.resize(3);
  sensor_msgs::PointCloud2Iterator<float> x(*cloud, "x"), y(*cloud, "y"), z(*cloud, "z");
  for (float offset : {-1.F, 0.F, 1.F}) {
    *x = 4.F;
    *y = offset;
    *z = 0.5F;
    ++x;
    ++y;
    ++z;
  }
  CudaPointCloud2 points;
  points.stream = stream;
  points.fromROSMsgAsync(cloud);
  geometry_msgs::msg::Pose robot, sensor;
  robot.orientation.w = sensor.orientation.w = 1.0;
  sensor.position.z = 2.0;
  for (bool projective : {false, true}) {
    SCOPED_TRACE(projective ? "projective" : "fixed");
    std::unique_ptr<cm::OccupancyGridMapInterface> map;
    if (projective)
      map = std::make_unique<cm::OccupancyGridMapProjectiveBlindSpot>(true, 40, 40, 0.5F);
    else
      map = std::make_unique<cm::OccupancyGridMapFixedBlindSpot>(true, 40, 40, 0.5F);
    map->setCudaStream(stream);
    map->initRosParam(*parameters->get_node_parameters_interface());
    map->setHeightLimit(-1.0, 2.0);
    map->updateOrigin(-10.0, -10.0);
    map->resetMaps();
    map->updateWithPointCloud(points, points, robot, sensor);
    map->copyDeviceCostmapToHost();
    ASSERT_EQ(cudaStreamSynchronize(stream), cudaSuccess);
    const auto * data = map->getCharMap();
    EXPECT_GT(std::count(data, data + 1600, ogm::cost_value::FREE_SPACE), 0);
    unsigned int mx, my;
    ASSERT_TRUE(map->worldToMap(4.0, 0.0, mx, my));
    EXPECT_EQ(map->getCost(mx, my), ogm::cost_value::LETHAL_OBSTACLE);
    map->resetMaps();
    map->copyDeviceCostmapToHost();
    EXPECT_EQ(std::count(data, data + 1600, ogm::cost_value::NO_INFORMATION), 1600);
  }
}

TEST_F(CudaOccupancy, BinaryAndLogOddsGpuUpdatesMatchCpuAndShiftOrigin)
{
  rclcpp::NodeOptions options;
  options.parameter_overrides(
    {{"probability_matrix.occupied_to_occupied", 0.95},
     {"probability_matrix.occupied_to_free", 0.05},
     {"probability_matrix.free_to_free", 0.8},
     {"probability_matrix.free_to_occupied", 0.2},
     {"v_ratio", 10.0}});
  cm::OccupancyGridMapFixedBlindSpot cpu_map(false, 8, 8, 0.5F);
  cm::OccupancyGridMapFixedBlindSpot gpu_map(true, 8, 8, 0.5F);
  gpu_map.setCudaStream(stream);
  for (bool log_odds : {false, true}) {
    SCOPED_TRACE(log_odds ? "log odds" : "binary");
    std::unique_ptr<cm::OccupancyGridMapUpdaterInterface> cpu, gpu;
    if (log_odds) {
      cpu = std::make_unique<cm::OccupancyGridMapLOBFUpdater>(false, 8, 8, 0.5F);
      gpu = std::make_unique<cm::OccupancyGridMapLOBFUpdater>(true, 8, 8, 0.5F);
    } else {
      cpu = std::make_unique<cm::OccupancyGridMapBBFUpdater>(false, 8, 8, 0.5F);
      gpu = std::make_unique<cm::OccupancyGridMapBBFUpdater>(true, 8, 8, 0.5F);
    }
    gpu->setCudaStream(stream);
    auto cpu_parameters = std::make_shared<rclcpp::Node>("cpu_updater_parameters", options);
    auto gpu_parameters = std::make_shared<rclcpp::Node>("gpu_updater_parameters", options);
    cpu->initRosParam(*cpu_parameters->get_node_parameters_interface());
    gpu->initRosParam(*gpu_parameters->get_node_parameters_interface());
    cpu->resetMaps();
    gpu->resetMaps();
    for (int frame = 0; frame < 3; ++frame) {
      const std::array<unsigned char, 3> values{0, 255, 128};
      cpu_map.updateOrigin(frame * 0.5, 0.0);
      gpu_map.updateOrigin(frame * 0.5, 0.0);
      for (unsigned int cell = 0; cell < 64; ++cell)
        cpu_map.getCharMap()[cell] = values[(cell + frame) % 3];
      ASSERT_EQ(
        cudaMemcpyAsync(
          gpu_map.getDeviceCostmap().get(), cpu_map.getCharMap(), 64, cudaMemcpyHostToDevice,
          stream),
        cudaSuccess);
      ASSERT_TRUE(cpu->update(cpu_map));
      ASSERT_TRUE(gpu->update(gpu_map));
      gpu->copyDeviceCostmapToHost();
      for (unsigned int cell = 0; cell < 64; ++cell) {
        EXPECT_NEAR(cpu->getCharMap()[cell], gpu->getCharMap()[cell], 1);
      }
      EXPECT_DOUBLE_EQ(cpu->getOriginX(), gpu->getOriginX());
    }
  }
}

int main(int argc, char ** argv)
{
  testing::InitGoogleTest(&argc, argv);
  rclcpp::init(argc, argv);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
