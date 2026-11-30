// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#pragma once
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <autoware/diffusion_planner/diffusion_planner_core.hpp>
#include <autoware/lanelet2_utils/conversion.hpp>
#include <autoware_test_utils/autoware_test_utils.hpp>

#include <cstdlib>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <string>

namespace diffusion_test
{
namespace dp = autoware::diffusion_planner;
namespace fs = std::filesystem;
inline fs::path share(const std::string & package)
{
  return ament_index_cpp::get_package_share_directory(package);
}

inline fs::path cache(const std::string & profile)
{
  return fs::path(std::getenv("TEST_TMPDIR")) / profile;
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

inline const auto vehicle = autoware::vehicle_info_utils::createVehicleInfo(
  0.39, 0.42, 2.74, 1.64, 1.0, 1.03, 0.1, 0.1, 2.5, 0.7);

inline dp::DiffusionPlannerParams parameters(const std::string & type, const fs::path & weights)
{
  dp::DiffusionPlannerParams p{};
  p.model_type = type;
  p.base_model_directory = weights.string();
  p.args_filename = "diffusion_planner.param.json";
  p.single_step_model_filename = "diffusion_planner.onnx";
  p.encoder_model_filename = "diffusion_planner_encoder.onnx";
  p.decoder_model_filename = "diffusion_planner_decoder.onnx";
  p.turn_indicator_model_filename = "diffusion_planner_turn_indicator.onnx";
  const char * backend = std::getenv("DIFFUSION_TEST_BACKEND");
  p.backend = backend ? backend : "tensorrt";
  if (
    p.backend != "tensorrt" && p.backend != "ort_cpu" && p.backend != "ort_cuda" &&
    p.backend != "ort_tensorrt") {
    throw std::invalid_argument("Unsupported DIFFUSION_TEST_BACKEND: " + p.backend);
  }
  p.engine_cache_directory = cache(type + "-" + p.backend).string();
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

}  // namespace diffusion_test
