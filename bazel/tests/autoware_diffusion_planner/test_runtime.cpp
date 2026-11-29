// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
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
#include <string>
#include <thread>
#include <vector>

namespace dp = autoware::diffusion_planner;
namespace fs = std::filesystem;
using namespace std::chrono_literals;

namespace
{
fs::path share(const std::string & package)
{
  return ament_index_cpp::get_package_share_directory(package);
}

fs::path cache(const std::string & profile)
{
  return fs::path(std::getenv("TEST_TMPDIR")) / profile;
}

TEST(PlannerResources, LoadsIndexedPlugins)
{
  // TensorRT keeps creator pointers, so retain the library for the process lifetime.
  static void * const handle = dlopen(
    (share("autoware_tensorrt_plugins") / "plugins/libautoware_tensorrt_plugins.so").c_str(),
    RTLD_NOW | RTLD_LOCAL);
  ASSERT_NE(handle, nullptr) << dlerror();
}

// A read-only copy exercises installed-resource semantics without chmod'ing runfiles.
class Weights
{
public:
  Weights()
  {
    const auto source = share("autoware_diffusion_planner_models");
    path = cache("weights");
    fs::create_directories(path);
    for (const auto & entry : fs::directory_iterator(source)) {
      if (
        entry.path().extension() == ".onnx" ||
        entry.path().filename() == "diffusion_planner.param.json") {
        fs::copy_file(
          entry.path(), path / entry.path().filename(), fs::copy_options::overwrite_existing);
      }
    }
    fs::permissions(path, fs::perms::owner_read | fs::perms::owner_exec);
  }
  ~Weights() { fs::permissions(path, fs::perms::owner_all); }
  fs::path path;
};

const auto vehicle = autoware::vehicle_info_utils::createVehicleInfo(
  0.39, 0.42, 2.74, 1.64, 1.0, 1.03, 0.1, 0.1, 2.5, 0.7);

dp::DiffusionPlannerParams parameters(const std::string & type, const fs::path & weights)
{
  dp::DiffusionPlannerParams p{};
  p.model_type = type;
  p.base_model_directory = weights.string();
  p.args_filename = "diffusion_planner.param.json";
  p.single_step_model_filename = "diffusion_planner.onnx";
  p.encoder_model_filename = "diffusion_planner_encoder.onnx";
  p.decoder_model_filename = "diffusion_planner_decoder.onnx";
  p.turn_indicator_model_filename = "diffusion_planner_turn_indicator.onnx";
  p.engine_cache_directory = cache(type).string();
  p.backend = "tensorrt";
  p.trt_precision = "fp32";
  p.plugins_path =
    (share("autoware_tensorrt_plugins") / "plugins/libautoware_tensorrt_plugins.so").string();
  p.batch_size = 1;
  p.temperature_list = {0.0};
  p.velocity_smoothing_window = 8;
  p.stopping_threshold = 0.3;
  p.turn_indicator_keep_offset = -1.25;
  p.turn_indicator_hold_duration = 1.0;
  p.line_string_max_step_m = 5.0;
  p.traffic_light_group_msg_timeout_seconds = 0.2;
  p.dpm_solver_steps = 10;
  p.object_motion_resampling.enable = true;
  p.object_motion_resampling.max_extrapolation_time = 0.5;
  p.start_guidance_reference_distance_m = 10.0;
  p.start_guidance_max_scale = 30.0;
  p.stop_guidance_stop_acceleration_mps2 = 1.0;
  p.centerline_guidance_start_time_s = 2.0;
  return p;
}

struct Scene
{
  autoware_map_msgs::msg::LaneletMapBin map_bin;
  std::shared_ptr<const lanelet::LaneletMap> map;
  std::shared_ptr<dp::LaneletRoute> route = std::make_shared<dp::LaneletRoute>();
  std::shared_ptr<dp::Odometry> odometry = std::make_shared<dp::Odometry>();
  std::shared_ptr<dp::AccelWithCovarianceStamped> acceleration =
    std::make_shared<dp::AccelWithCovarianceStamped>();
  std::shared_ptr<dp::TrackedObjects> objects = std::make_shared<dp::TrackedObjects>();
  std::shared_ptr<dp::TurnIndicatorsReport> indicators =
    std::make_shared<dp::TurnIndicatorsReport>();

  Scene()
  {
    map_bin = autoware::test_utils::make_map_bin_msg(
      autoware::test_utils::get_absolute_path_to_lanelet_map(
        "autoware_diffusion_planner", "lanelet2_map.osm"),
      1.0);
    map = autoware::experimental::lanelet2_utils::from_autoware_map_msgs(map_bin);
    const auto lane = *map->laneletLayer.begin();
    const auto first = lane.centerline().front();
    const auto last = lane.centerline().back();
    odometry->header.frame_id = "map";
    odometry->pose.pose.position.x = first.x();
    odometry->pose.pose.position.y = first.y();
    odometry->pose.pose.position.z = first.z();
    odometry->pose.pose.orientation.w = 1.0;
    route->header.frame_id = "map";
    route->start_pose = odometry->pose.pose;
    route->goal_pose = route->start_pose;
    route->goal_pose.position.x = last.x();
    route->goal_pose.position.y = last.y();
    autoware_planning_msgs::msg::LaneletSegment segment;
    segment.preferred_primitive.id = lane.id();
    segment.preferred_primitive.primitive_type = "lane";
    segment.primitives.push_back(segment.preferred_primitive);
    route->segments.push_back(segment);
    indicators->report = dp::TurnIndicatorsReport::DISABLE;
  }
};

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
  const auto expected_engines = GetParam() == "single_step" ? 1 : 3;
  int count = 0;
  for (const auto & entry : fs::directory_iterator(p.engine_cache_directory)) {
    if (entry.path().extension() == ".engine") {
      ++count;
      EXPECT_GT(entry.file_size(), 0U);
    }
  }
  EXPECT_EQ(count, expected_engines);
  EXPECT_EQ(std::distance(fs::directory_iterator(weights.path), fs::directory_iterator{}), 5);
  dp::DiffusionPlannerCore reloaded(p, vehicle);
  reloaded.resolve_model_paths();
  reloaded.load_model();
  EXPECT_TRUE(reloaded.is_model_loaded());
}
INSTANTIATE_TEST_SUITE_P(TensorRT, PlannerModel, ::testing::Values("single_step", "multi_step"));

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
