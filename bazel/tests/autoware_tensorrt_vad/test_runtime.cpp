// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "data_types.hpp"
#include "networks/preprocess/multi_camera_preprocess.hpp"
#include "synchronization_strategy.hpp"
#include "utils/param_loader.hpp"
#include "vad_model.hpp"
#include "vad_node.hpp"

#include <ament_index_cpp/get_package_share_directory.hpp>
#include <image_transport/image_transport.hpp>
#include <rclcpp/parameter_map.hpp>

#include <tf2_msgs/msg/tf_message.hpp>

#include <gtest/gtest.h>
#include <unistd.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace fs = std::filesystem;
namespace vad = autoware::tensorrt_vad;
using namespace std::chrono_literals;

namespace
{
void cuda_check(cudaError_t error)
{
  if (error != cudaSuccess) throw std::runtime_error(cudaGetErrorString(error));
}

class VadRuntime : public ::testing::Test
{
protected:
  static inline fs::path directory, inputs, engines;
  static inline std::shared_ptr<vad::RosVadLogger> logger;
  static void SetUpTestSuite()
  {
    rclcpp::init(0, nullptr);
    directory = fs::temp_directory_path() / ("autoware_vad_" + std::to_string(getpid()));
    inputs = directory / "inputs";
    engines = directory / "engines";
    fs::create_directories(inputs);
    fs::create_directories(engines);
    const auto share = ament_index_cpp::get_package_share_directory("autoware_tensorrt_vad_models");
    for (const auto & name :
         {"vad-carla-tiny.param.json", "vad-carla-tiny_backbone.onnx", "vad-carla-tiny_head.onnx",
          "vad-carla-tiny_head_no_prev.onnx"}) {
      fs::copy_file(fs::path(share) / name, inputs / name, fs::copy_options::overwrite_existing);
      fs::permissions(
        inputs / name, fs::perms::owner_read | fs::perms::group_read | fs::perms::others_read);
    }
    logger = std::make_shared<vad::RosVadLogger>(rclcpp::get_logger("vad_native_test"));
  }
  static void TearDownTestSuite()
  {
    logger.reset();
    fs::remove_all(directory);
    rclcpp::shutdown();
  }
  static vad::VadConfig config()
  {
    const auto m = vad::utils::load_model_params((inputs / "vad-carla-tiny.param.json").string());
    vad::VadConfig c{};
    c.num_cameras = 6;
    c.bev_h = m.bev_height;
    c.bev_w = m.bev_width;
    c.bev_feature_dim = m.bev_feature_dim;
    c.downsample_factor = m.downsample_factor;
    c.num_decoder_layers = m.num_decoder_layers;
    c.prediction_num_queries = m.prediction_num_queries;
    c.prediction_num_classes = m.prediction_num_classes;
    c.prediction_bbox_pred_dim = m.prediction_bbox_pred_dim;
    c.prediction_trajectory_modes = m.prediction_trajectory_modes;
    c.prediction_timesteps = m.prediction_timesteps;
    c.planning_ego_commands = m.planning_ego_commands;
    c.planning_timesteps = m.planning_timesteps;
    c.can_bus_dim = m.can_bus_dim;
    c.map_num_queries = m.map_num_queries;
    c.map_num_class = m.map_num_classes;
    c.map_num_classes = m.map_num_classes;
    c.map_points_per_polylines = m.map_points_per_polyline;
    c.target_image_width = m.target_image_width;
    c.target_image_height = m.target_image_height;
    c.input_image_width = 1600;
    c.input_image_height = 900;
    c.image_normalization_param_mean = m.image_normalization_mean;
    c.image_normalization_param_std = m.image_normalization_std;
    c.detection_range = {-30.0F, -16.0F, -0.355F, 30.0F, 16.0F, 4.645F};
    c.map_class_names = m.map_classes;
    c.bbox_class_names = m.object_classes;
    for (const auto & name : c.map_class_names) c.map_confidence_thresholds[name] = 0.5F;
    for (const auto & name : c.bbox_class_names) c.object_confidence_thresholds[name] = 0.5F;
    c.plugins_path = ament_index_cpp::get_package_share_directory("autoware_tensorrt_plugins") +
                     "/plugins/libautoware_tensorrt_plugins.so";
    c.nets_config = {
      {"backbone", {}},
      {"head", {{"mlvl_feats.0", {{"net", "backbone"}, {"name", "out.0"}}}}},
      {"head_no_prev", {{"mlvl_feats.0", {{"net", "backbone"}, {"name", "out.0"}}}}}};
    return c;
  }
  static auto trt_config(const std::string & name)
  {
    const auto stem = "vad-carla-tiny_" + name;
    return autoware::tensorrt_common::TrtCommonConfig(
      (inputs / (stem + ".onnx")).string(), name == "backbone" ? "fp16" : "fp32",
      (engines / (stem + ".engine")).string(), 5ULL << 30U);
  }
  static auto model(const vad::VadConfig & c)
  {
    return std::make_unique<vad::VadModel<vad::RosVadLogger>>(
      c, trt_config("backbone"), trt_config("head"), trt_config("head_no_prev"), logger);
  }
  static void finite_predictions(const vad::VadOutputData & output)
  {
    ASSERT_EQ(output.predicted_trajectory.size(), 12U);
    ASSERT_EQ(output.predicted_trajectories.size(), 6U);
    for (float v : output.predicted_trajectory) EXPECT_TRUE(std::isfinite(v));
    for (const auto & [command, trajectory] : output.predicted_trajectories) {
      EXPECT_GE(command, 0);
      EXPECT_LT(command, 6);
      ASSERT_EQ(trajectory.size(), 12U);
      for (float v : trajectory) EXPECT_TRUE(std::isfinite(v));
    }
    for (const auto & object : output.predicted_objects) {
      EXPECT_TRUE(std::isfinite(object.confidence));
      for (float v : object.bbox) EXPECT_TRUE(std::isfinite(v));
      for (const auto & path : object.trajectories)
        for (const auto & point : path.trajectory)
          for (float v : point) EXPECT_TRUE(std::isfinite(v));
    }
    for (const auto & line : output.map_polylines)
      for (const auto & point : line.points)
        for (float v : point) EXPECT_TRUE(std::isfinite(v));
  }
};

TEST(VadTransport, RawAndCompressedPluginsLoad)
{
  const auto transports = image_transport::getLoadableTransports();
  for (const auto & name : {"image_transport/raw", "image_transport/compressed"}) {
    EXPECT_NE(std::find(transports.begin(), transports.end(), name), transports.end()) << name;
  }
}

TEST_F(VadRuntime, FrameSynchronizationAndMissingImages)
{
  vad::VadInputTopicData frame(6);
  vad::FrontCriticalSynchronizationStrategy strategy(0, 100.0);
  EXPECT_FALSE(frame.is_complete());
  EXPECT_FALSE(strategy.is_ready(frame));
  auto image = std::make_shared<sensor_msgs::msg::Image>();
  image->header.stamp.sec = 1;
  image->width = 16;
  image->height = 16;
  image->encoding = "bgr8";
  image->step = 48;
  image->data.assign(768, 127);
  frame.set_image(0, image);
  auto odometry = std::make_shared<nav_msgs::msg::Odometry>();
  odometry->header.stamp = image->header.stamp;
  auto acceleration = std::make_shared<geometry_msgs::msg::AccelWithCovarianceStamped>();
  acceleration->header.stamp = image->header.stamp;
  frame.set_kinematic_state(odometry);
  frame.set_acceleration(acceleration);
  for (std::size_t i = 0; i < 6; ++i)
    frame.set_camera_info(i, std::make_shared<sensor_msgs::msg::CameraInfo>());
  EXPECT_TRUE(strategy.is_ready(frame));
  EXPECT_TRUE(strategy.is_dropped(frame));
  auto filled = strategy.fill_dropped_data(frame);
  ASSERT_TRUE(filled);
  EXPECT_TRUE(filled->is_complete());
  EXPECT_TRUE(
    std::all_of(filled->images[1]->data.begin(), filled->images[1]->data.end(), [](auto v) {
      return v == 0;
    }));
  EXPECT_EQ(frame.images[0]->data[0], 127);
  acceleration->header.stamp.sec = 2;
  EXPECT_FALSE(strategy.is_synchronized(frame));
  frame.reset();
  EXPECT_FALSE(frame.is_complete());
  EXPECT_FALSE(strategy.is_ready(frame));
}

TEST_F(VadRuntime, CudaPreprocessingLayoutAndInputValidation)
{
  auto c = config();
  c.input_image_width = 16;
  c.input_image_height = 16;
  c.target_image_width = 8;
  c.target_image_height = 8;
  vad::MultiCameraPreprocessor processor(c.create_multi_camera_preprocess_config(), logger);
  std::vector<cv::Mat> images;
  for (int i = 0; i < 6; ++i)
    images.emplace_back(16, 16, CV_8UC3, cv::Scalar(10 + i, 40 + i, 90 + i));
  float * device = nullptr;
  cuda_check(cudaMalloc(reinterpret_cast<void **>(&device), 6 * 3 * 64 * sizeof(float)));
  const auto status = processor.preprocess_images(images, device, nullptr);
  if (status != cudaSuccess) {
    cudaFree(device);
    FAIL() << cudaGetErrorString(status);
  }
  std::vector<float> actual(6 * 3 * 64);
  cuda_check(
    cudaMemcpy(actual.data(), device, actual.size() * sizeof(float), cudaMemcpyDeviceToHost));
  images.pop_back();
  EXPECT_EQ(processor.preprocess_images(images, device, nullptr), cudaErrorInvalidValue);
  cuda_check(cudaFree(device));
  for (int n = 0; n < 6; ++n) {
    const float rgb[] = {90.0F + n, 40.0F + n, 10.0F + n};
    for (int channel = 0; channel < 3; ++channel)
      for (int pixel = 0; pixel < 64; ++pixel)
        EXPECT_NEAR(
          actual[(n * 3 + channel) * 64 + pixel],
          (rgb[channel] - c.image_normalization_param_mean[channel]) /
            c.image_normalization_param_std[channel],
          1e-5F);
  }
}

TEST_F(VadRuntime, FirstFrameTemporalBuffersAndEngineReload)
{
  const auto c = config();
  vad::VadInputData input;
  for (int i = 0; i < 6; ++i)
    input.camera_images.emplace_back(900, 1600, CV_8UC3, cv::Scalar(17 + i, 83, 159 - i));
  input.shift = {0, 0};
  input.can_bus.assign(18, 0);
  input.command = 3;
  const std::vector<float> projection{320, 0, 320, 0, 0, 320, 192, 0, 0, 0, 1, 0, 0, 0, 0, 1};
  for (int i = 0; i < 6; ++i)
    input.vad_base2img.insert(input.vad_base2img.end(), projection.begin(), projection.end());
  {
    auto runtime = model(c);
    ASSERT_TRUE(runtime->is_first_frame_);
    auto first = runtime->infer(input);
    ASSERT_TRUE(first);
    finite_predictions(*first);
    EXPECT_FALSE(runtime->is_first_frame_);
    EXPECT_FALSE(runtime->nets_.contains("head_no_prev"));
    void * a = runtime->bev_buf_a_;
    void * b = runtime->bev_buf_b_;
    ASSERT_NE(a, nullptr);
    ASSERT_NE(b, nullptr);
    EXPECT_NE(a, b);
    EXPECT_TRUE(runtime->prev_is_a_);
    auto second = runtime->infer(input);
    ASSERT_TRUE(second);
    finite_predictions(*second);
    EXPECT_FALSE(runtime->prev_is_a_);
    auto third = runtime->infer(input);
    ASSERT_TRUE(third);
    finite_predictions(*third);
    EXPECT_TRUE(runtime->prev_is_a_);
    EXPECT_EQ(runtime->bev_buf_a_, a);
    EXPECT_EQ(runtime->bev_buf_b_, b);
    EXPECT_EQ(runtime->bev_nbytes_, static_cast<std::size_t>(106 * 200 * 256 * sizeof(float)));
    input.camera_images.pop_back();
    EXPECT_FALSE(runtime->infer(input));
    EXPECT_TRUE(runtime->prev_is_a_);
    input.camera_images.emplace_back(900, 1600, CV_8UC3, cv::Scalar(17, 83, 159));
  }
  std::vector<fs::file_time_type> times;
  for (const auto & name : {"backbone", "head", "head_no_prev"}) {
    const auto engine = engines / (std::string("vad-carla-tiny_") + name + ".engine");
    ASSERT_GT(fs::file_size(engine), 0U);
    times.push_back(fs::last_write_time(engine));
  }
  {
    auto reloaded = model(c);
    auto result = reloaded->infer(input);
    ASSERT_TRUE(result);
    finite_predictions(*result);
  }
  std::size_t n = 0;
  for (const auto & name : {"backbone", "head", "head_no_prev"})
    EXPECT_EQ(
      fs::last_write_time(engines / (std::string("vad-carla-tiny_") + name + ".engine")),
      times[n++]);
  EXPECT_FALSE(fs::exists(inputs / "vad-carla-tiny_backbone.engine"));
}

TEST_F(VadRuntime, RosCameraFramesPublishPlanningAndPerception)
{
  const auto share =
    fs::path(ament_index_cpp::get_package_share_directory("autoware_tensorrt_vad"));
  std::vector<rclcpp::Parameter> parameters;
  for (const auto & file :
       {"vad_carla_tiny.param.yaml", "object_class_remapper_carla_tiny.param.yaml"}) {
    for (const auto & [name, values] :
         rclcpp::parameter_map_from_yaml_file((share / "config" / file).string())) {
      (void)name;
      for (const auto & parameter : values) {
        if (parameter.get_type() == rclcpp::ParameterType::PARAMETER_STRING) {
          auto text = parameter.as_string();
          for (const auto & [from, to] : std::vector<std::pair<std::string, std::string>>{
                 {"$(var model_path)", inputs.string()},
                 {"$(var engine_cache_path)", engines.string()},
                 {"$(var plugins_path)",
                  ament_index_cpp::get_package_share_directory("autoware_tensorrt_plugins")}}) {
            if (const auto pos = text.find(from); pos != std::string::npos)
              text.replace(pos, from.size(), to);
          }
          parameters.emplace_back(parameter.get_name(), text);
        } else if (parameter.get_name() == "node_params.use_raw") {
          parameters.emplace_back(parameter.get_name(), std::vector<bool>(6, true));
        } else {
          parameters.push_back(parameter);
        }
      }
    }
  }
  auto node = std::make_shared<vad::VadNode>(rclcpp::NodeOptions().parameter_overrides(parameters));
  auto peer = std::make_shared<rclcpp::Node>("vad_peer");
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node);
  executor.add_node(peer);
  int trajectories = 0, candidates = 0, objects = 0, maps = 0;
  auto trajectory_sub = peer->create_subscription<autoware_planning_msgs::msg::Trajectory>(
    "/vad_node/output/trajectory", 10, [&](const autoware_planning_msgs::msg::Trajectory & value) {
      EXPECT_EQ(value.points.size(), 7U);
      for (const auto & p : value.points) {
        EXPECT_TRUE(std::isfinite(p.pose.position.x));
        EXPECT_TRUE(std::isfinite(p.pose.position.y));
      }
      ++trajectories;
    });
  auto candidates_sub =
    peer->create_subscription<autoware_internal_planning_msgs::msg::CandidateTrajectories>(
      "/vad_node/output/trajectories", 10,
      [&](const autoware_internal_planning_msgs::msg::CandidateTrajectories & value) {
        EXPECT_EQ(value.candidate_trajectories.size(), 6U);
        ++candidates;
      });
  auto objects_sub = peer->create_subscription<autoware_perception_msgs::msg::PredictedObjects>(
    "/vad_node/output/objects", 10,
    [&](const autoware_perception_msgs::msg::PredictedObjects &) { ++objects; });
  auto maps_sub = peer->create_subscription<visualization_msgs::msg::MarkerArray>(
    "/vad_node/output/map", 10, [&](const visualization_msgs::msg::MarkerArray &) { ++maps; });
  auto tf = peer->create_publisher<tf2_msgs::msg::TFMessage>(
    "/tf_static", rclcpp::QoS(10).transient_local());
  auto odometry =
    peer->create_publisher<nav_msgs::msg::Odometry>("/vad_node/input/kinematic_state", 10);
  auto acceleration = peer->create_publisher<geometry_msgs::msg::AccelWithCovarianceStamped>(
    "/vad_node/input/acceleration", 10);
  std::vector<rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr> images;
  std::vector<rclcpp::Publisher<sensor_msgs::msg::CameraInfo>::SharedPtr> infos;
  tf2_msgs::msg::TFMessage transforms;
  for (int i = 0; i < 6; ++i) {
    images.push_back(peer->create_publisher<sensor_msgs::msg::Image>(
      "/vad_node/input/image" + std::to_string(i), rclcpp::SensorDataQoS()));
    infos.push_back(peer->create_publisher<sensor_msgs::msg::CameraInfo>(
      "/vad_node/input/camera_info" + std::to_string(i), rclcpp::SensorDataQoS()));
    geometry_msgs::msg::TransformStamped t;
    t.header.frame_id = "base_link";
    t.child_frame_id = "vad_camera_" + std::to_string(i);
    t.transform.rotation.w = 1.0;
    transforms.transforms.push_back(t);
  }
  const auto deadline = std::chrono::steady_clock::now() + 30s;
  while (std::chrono::steady_clock::now() < deadline &&
         (trajectories < 2 || candidates < 2 || objects < 2 || maps < 2)) {
    tf->publish(transforms);
    const auto stamp = peer->now();
    nav_msgs::msg::Odometry state;
    state.header.stamp = stamp;
    state.pose.pose.orientation.w = 1.0;
    state.twist.twist.linear.x = 2.0;
    odometry->publish(state);
    geometry_msgs::msg::AccelWithCovarianceStamped accel;
    accel.header.stamp = stamp;
    acceleration->publish(accel);
    for (int i = 5; i >= 0; --i) {
      sensor_msgs::msg::CameraInfo info;
      info.header.stamp = stamp;
      info.header.frame_id = "vad_camera_" + std::to_string(i);
      info.width = 1600;
      info.height = 900;
      info.k = {800, 0, 800, 0, 800, 450, 0, 0, 1};
      infos[i]->publish(info);
      sensor_msgs::msg::Image image;
      image.header = info.header;
      image.width = 1600;
      image.height = 900;
      image.encoding = "bgr8";
      image.step = 4800;
      image.data.assign(1600 * 900 * 3, 127);
      images[i]->publish(image);
    }
    executor.spin_some();
    std::this_thread::sleep_for(30ms);
  }
  EXPECT_GE(trajectories, 2);
  EXPECT_GE(candidates, 2);
  EXPECT_GE(objects, 2);
  EXPECT_GE(maps, 2);
  executor.remove_node(node);
  executor.remove_node(peer);
}
}  // namespace
