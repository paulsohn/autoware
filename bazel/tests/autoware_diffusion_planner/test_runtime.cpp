// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "runtime_fixture.hpp"

#include <ament_index_cpp/get_package_share_directory.hpp>
#include <autoware/diffusion_planner/diffusion_planner_core.hpp>
#include <autoware/diffusion_planner/diffusion_planner_node.hpp>
#include <autoware/diffusion_planner/dimensions.hpp>
#include <autoware/lanelet2_utils/conversion.hpp>
#include <autoware_test_utils/autoware_test_utils.hpp>

#include <dlfcn.h>
#include <gtest/gtest.h>

#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace dp = autoware::diffusion_planner;
namespace fs = std::filesystem;
using namespace std::chrono_literals;

namespace
{
using namespace diffusion_test;

TEST(PlannerResources, LoadsIndexedPlugins)
{
  // TensorRT keeps creator pointers, so retain the library for the process lifetime.
  static void * const handle = dlopen(
    (share("autoware_tensorrt_plugins") / "plugins/libautoware_tensorrt_plugins.so").c_str(),
    RTLD_NOW | RTLD_LOCAL);
  ASSERT_NE(handle, nullptr) << dlerror();
}

void finite_trajectory(const dp::Trajectory & trajectory)
{
  ASSERT_EQ(trajectory.header.frame_id, "map");
  ASSERT_EQ(trajectory.points.size(), dp::OUTPUT_T);
  for (const auto & point : trajectory.points) {
    EXPECT_TRUE(std::isfinite(point.pose.position.x));
    EXPECT_TRUE(std::isfinite(point.pose.position.y));
    EXPECT_TRUE(std::isfinite(point.longitudinal_velocity_mps));
  }
}

class PlannerModel : public ::testing::TestWithParam<std::string>
{
};

TEST_P(PlannerModel, LoadsReadOnlyInputsPlansHistoryAndReloadsCache)
{
  Weights weights;
  const auto p = parameters(GetParam(), weights.path);
  Scene scene;
  {
    dp::DiffusionPlannerCore core(p, vehicle);
    EXPECT_FALSE(core.run_inference({}).has_value());
    core.resolve_model_paths();
    core.load_model();
    ASSERT_TRUE(core.is_model_loaded());
    core.set_map(scene.map);
    ASSERT_TRUE(core.is_map_loaded());
    EXPECT_FALSE(core.create_frame_context(
      nullptr, scene.acceleration, scene.objects, {}, scene.indicators, scene.route,
      rclcpp::Time(1, 0)));
    for (int frame = 0; frame < 2; ++frame) {
      scene.odometry->header.stamp = rclcpp::Time(10, frame * 100000000);
      const auto context = core.create_frame_context(
        scene.odometry, scene.acceleration, scene.objects, {}, scene.indicators, scene.route,
        rclcpp::Time(scene.odometry->header.stamp));
      ASSERT_TRUE(context);
      const auto input = core.create_input_data(*context);
      const auto result = core.run_inference(input);
      ASSERT_TRUE(result.has_value()) << result.error();
      ASSERT_EQ(
        result->outputs.first.size(),
        dp::MAX_NUM_AGENTS * (GetParam() == "single_step" ? dp::OUTPUT_T : dp::OUTPUT_T + 1) *
          dp::POSE_DIM);
      ASSERT_EQ(result->outputs.second.size(), dp::TURN_INDICATOR_OUTPUT_DIM);
      for (float value : result->outputs.first) ASSERT_TRUE(std::isfinite(value));
      const auto output =
        core.create_planner_output(*result, *context, context->frame_time, dp::UUID{});
      finite_trajectory(output.trajectory);
      EXPECT_EQ(output.candidate_trajectories.candidate_trajectories.size(), 1U);
      EXPECT_TRUE(output.predicted_objects.objects.empty());
      EXPECT_GE(output.turn_indicators_command.command, dp::TurnIndicatorsCommand::NO_COMMAND);
      EXPECT_LE(output.turn_indicators_command.command, dp::TurnIndicatorsCommand::ENABLE_RIGHT);
      EXPECT_GT(result->inference_time_ms, 0.0);
    }
  }
  if (p.backend == "tensorrt") {
    const auto expected_engines = GetParam() == "single_step" ? 1 : 3;
    int count = 0;
    for (const auto & entry : fs::directory_iterator(p.engine_cache_directory)) {
      if (entry.path().extension() == ".engine") {
        ++count;
        EXPECT_GT(entry.file_size(), 0U);
      }
    }
    EXPECT_EQ(count, expected_engines);
  }
  EXPECT_EQ(std::distance(fs::directory_iterator(weights.path), fs::directory_iterator{}), 5);
  dp::DiffusionPlannerCore reloaded(p, vehicle);
  reloaded.resolve_model_paths();
  reloaded.load_model();
  EXPECT_TRUE(reloaded.is_model_loaded());
}
INSTANTIATE_TEST_SUITE_P(
  RuntimeBackend, PlannerModel, ::testing::Values("single_step", "multi_step"));

TEST(PlannerNode, PublishesTrajectoryAndHandlesGuidanceService)
{
  Weights weights;
  const auto p = parameters("multi_step", weights.path);
  rclcpp::NodeOptions options;
  options.parameter_overrides(
    {{"model.type", p.model_type},
     {"model.backend", p.backend},
     {"model.base_model_directory", p.base_model_directory},
     {"model.engine_cache_directory", p.engine_cache_directory},
     {"model.use_cuda_graph", false},
     {"plugins_path", p.plugins_path},
     {"wheel_radius", 0.39},
     {"wheel_width", 0.42},
     {"wheel_base", 2.74},
     {"wheel_tread", 1.64},
     {"front_overhang", 1.0},
     {"rear_overhang", 1.03},
     {"left_overhang", 0.1},
     {"right_overhang", 0.1},
     {"vehicle_height", 2.5},
     {"max_steer_angle", 0.7}});
  auto planner = std::make_shared<dp::DiffusionPlanner>(options);
  auto peer = std::make_shared<rclcpp::Node>("diffusion_runtime_peer");
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(planner);
  executor.add_node(peer);
  auto client = peer->create_client<std_srvs::srv::SetBool>(
    "/diffusion_planner/service/set_centerline_guidance_enabled");
  ASSERT_TRUE(client->wait_for_service(5s));
  auto request = std::make_shared<std_srvs::srv::SetBool::Request>();
  request->data = false;
  auto reply = client->async_send_request(request);
  ASSERT_EQ(executor.spin_until_future_complete(reply, 5s), rclcpp::FutureReturnCode::SUCCESS);
  ASSERT_TRUE(reply.get()->success);
  const std::string base = "/diffusion_planner/input/";
  auto odom = peer->create_publisher<dp::Odometry>(base + "odometry", 1);
  auto accel = peer->create_publisher<dp::AccelWithCovarianceStamped>(base + "acceleration", 1);
  auto objects = peer->create_publisher<dp::TrackedObjects>(base + "tracked_objects", 1);
  auto indicators = peer->create_publisher<dp::TurnIndicatorsReport>(base + "turn_indicators", 1);
  auto route =
    peer->create_publisher<dp::LaneletRoute>(base + "route", rclcpp::QoS(1).transient_local());
  auto map = peer->create_publisher<autoware_map_msgs::msg::LaneletMapBin>(
    base + "vector_map", rclcpp::QoS(1).transient_local());
  std::optional<dp::Trajectory> received;
  auto subscription = peer->create_subscription<dp::Trajectory>(
    "/diffusion_planner/output/trajectory", 1,
    [&](const dp::Trajectory & message) { received = message; });
  Scene scene;
  const auto deadline = std::chrono::steady_clock::now() + 30s;
  while (!received && std::chrono::steady_clock::now() < deadline) {
    scene.odometry->header.stamp = peer->now();
    odom->publish(*scene.odometry);
    accel->publish(*scene.acceleration);
    objects->publish(*scene.objects);
    indicators->publish(*scene.indicators);
    route->publish(*scene.route);
    map->publish(scene.map_bin);
    executor.spin_some();
    std::this_thread::sleep_for(100ms);
  }
  ASSERT_TRUE(received);
  finite_trajectory(*received);
  executor.remove_node(planner);
  executor.remove_node(peer);
}
}  // namespace

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  setenv("ROS_DOMAIN_ID", "111", 1);
  rclcpp::init(argc, argv);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
