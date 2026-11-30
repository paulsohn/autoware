// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include "runtime_fixture.hpp"

#include <autoware/diffusion_planner/dimensions.hpp>
#include <nlohmann/json.hpp>

#include <gtest/gtest.h>
#include <onnxruntime_cxx_api.h>

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <unordered_map>
#include <vector>

namespace dp = autoware::diffusion_planner;
namespace dt = diffusion_test;
using Floats = dp::preprocess::InputDataMap;
using Bools = std::unordered_map<std::string, std::vector<uint8_t>>;

namespace
{
void require(bool condition, const std::string & message)
{
  if (!condition) throw std::runtime_error(message);
}

struct Tensor
{
  std::vector<int64_t> shape;
  std::vector<float> values;
};
using Outputs = std::map<std::string, Tensor>;
using Shapes = std::map<std::string, std::vector<int64_t>>;

template <size_t N>
std::vector<int64_t> dimensions(const std::array<int64_t, N> & value)
{
  return {value.begin(), value.end()};
}

// Bind the exported graph's dynamic axes to the component's public batch-one schema.
const Shapes input_shapes{
  {"sampled_trajectories", dimensions(dp::SAMPLED_TRAJECTORIES_SHAPE)},
  {"ego_agent_past", dimensions(dp::EGO_HISTORY_SHAPE)},
  {"ego_current_state", dimensions(dp::EGO_CURRENT_STATE_SHAPE)},
  {"neighbor_agents_past", dimensions(dp::NEIGHBOR_SHAPE)},
  {"static_objects", dimensions(dp::STATIC_OBJECTS_SHAPE)},
  {"lanes", dimensions(dp::LANES_SHAPE)},
  {"lanes_speed_limit", dimensions(dp::LANES_SPEED_LIMIT_SHAPE)},
  {"lanes_has_speed_limit", dimensions(dp::LANES_HAS_SPEED_LIMIT_SHAPE)},
  {"route_lanes", dimensions(dp::ROUTE_LANES_SHAPE)},
  {"route_lanes_speed_limit", dimensions(dp::ROUTE_LANES_SPEED_LIMIT_SHAPE)},
  {"route_lanes_has_speed_limit", dimensions(dp::ROUTE_LANES_HAS_SPEED_LIMIT_SHAPE)},
  {"polygons", dimensions(dp::POLYGONS_SHAPE)},
  {"line_strings", dimensions(dp::LINE_STRINGS_SHAPE)},
  {"goal_pose", dimensions(dp::GOAL_POSE_SHAPE)},
  {"ego_shape", dimensions(dp::EGO_SHAPE_SHAPE)},
  {"turn_indicators", dimensions(dp::TURN_INDICATORS_SHAPE)},
  {"delay", dimensions(dp::DELAY_SHAPE)},
  {"encoding", {1, dp::ENCODING_TOKEN_NUM, dp::HIDDEN_DIM}},
  {"diffusion_time", {1, dp::MAX_NUM_AGENTS, dp::OUTPUT_T + 1, 1}},
  {"final_x0", dimensions(dp::SAMPLED_TRAJECTORIES_SHAPE)},
};

Bools speed_masks(const Floats & input)
{
  Bools result;
  for (const std::string name : {"lanes", "route_lanes"}) {
    const auto & speeds = input.at(name + "_speed_limit");
    auto & mask = result[name + "_has_speed_limit"];
    mask.reserve(speeds.size());
    for (float value : speeds) mask.push_back(value > 0.0F ? 1 : 0);
  }
  return result;
}

void providers(
  Ort::SessionOptions & options, const std::string & provider, const std::string & plugins)
{
  const auto & api = Ort::GetApi();
  if (provider == "tensorrt") {
    OrtTensorRTProviderOptionsV2 * trt = nullptr;
    Ort::ThrowOnError(api.CreateTensorRTProviderOptions(&trt));
    const char * keys[] = {"trt_extra_plugin_lib_paths", "trt_fp16_enable"};
    const char * values[] = {plugins.c_str(), "0"};
    auto status = api.UpdateTensorRTProviderOptions(trt, keys, values, 2);
    if (status) {
      api.ReleaseTensorRTProviderOptions(trt);
      Ort::ThrowOnError(status);
    }
    status = api.SessionOptionsAppendExecutionProvider_TensorRT_V2(options, trt);
    api.ReleaseTensorRTProviderOptions(trt);
    Ort::ThrowOnError(status);
  }
  if (provider != "cpu") {
    OrtCUDAProviderOptionsV2 * cuda = nullptr;
    Ort::ThrowOnError(api.CreateCUDAProviderOptions(&cuda));
    const char * keys[] = {"use_tf32"};
    const char * values[] = {"0"};
    auto status = api.UpdateCUDAProviderOptions(cuda, keys, values, 1);
    if (status) {
      api.ReleaseCUDAProviderOptions(cuda);
      Ort::ThrowOnError(status);
    }
    status = api.SessionOptionsAppendExecutionProvider_CUDA_V2(options, cuda);
    api.ReleaseCUDAProviderOptions(cuda);
    Ort::ThrowOnError(status);
  }
}

Outputs run_stage(
  const std::string & stage, const std::string & provider, const std::string & model,
  const std::string & plugins, const Floats & floats, const Bools & bools, const Shapes & expected,
  const std::string & sample)
{
  Ort::Env env(ORT_LOGGING_LEVEL_WARNING, "diffusion-stage");
  Ort::SessionOptions options;
  options.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
  const auto prefix = dt::cache(stage + "-" + provider + "-" + sample).string();
  options.EnableProfiling(prefix.c_str());
  providers(options, provider, plugins);
  Ort::Session session(env, model.c_str(), options);
  Ort::AllocatorWithDefaultOptions allocator;
  auto memory = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);
  std::vector<std::string> names;
  std::vector<const char *> input_names;
  std::vector<Ort::Value> input_values;
  const auto count = session.GetInputCount();
  names.reserve(count);
  input_names.reserve(count);
  input_values.reserve(count);
  for (size_t i = 0; i < count; ++i) {
    auto name = session.GetInputNameAllocated(i, allocator);
    names.emplace_back(name.get());
    input_names.push_back(names.back().c_str());
    auto type = session.GetInputTypeInfo(i);
    auto info = type.GetTensorTypeAndShapeInfo();
    const auto metadata_shape = info.GetShape();
    const auto & shape = input_shapes.at(names.back());
    require(metadata_shape.size() == shape.size(), "Model input rank mismatch: " + names.back());
    for (size_t axis = 0; axis < shape.size(); ++axis) {
      require(
        metadata_shape[axis] < 0 || metadata_shape[axis] == shape[axis],
        "Model input dimension mismatch: " + names.back());
    }
    const auto elements = std::accumulate(
      shape.begin(), shape.end(), size_t{1},
      [](size_t n, int64_t d) { return n * static_cast<size_t>(d); });
    if (info.GetElementType() == ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT) {
      const auto & values = floats.at(names.back());
      require(values.size() == elements, "FLOAT input size mismatch: " + names.back());
      require(
        std::all_of(values.begin(), values.end(), [](float v) { return std::isfinite(v); }),
        "Nonfinite FLOAT input: " + names.back());
      input_values.push_back(
        Ort::Value::CreateTensor<float>(
          memory, const_cast<float *>(values.data()), values.size(), shape.data(), shape.size()));
    } else {
      require(
        info.GetElementType() == ONNX_TENSOR_ELEMENT_DATA_TYPE_BOOL,
        "Unsupported model input type: " + names.back());
      const auto & values = bools.at(names.back());
      require(values.size() == elements, "BOOL input size mismatch: " + names.back());
      input_values.push_back(
        Ort::Value::CreateTensor(
          memory, const_cast<uint8_t *>(values.data()), values.size(), shape.data(), shape.size(),
          ONNX_TENSOR_ELEMENT_DATA_TYPE_BOOL));
    }
  }
  std::vector<const char *> output_names;
  for (const auto & [name, _] : expected) output_names.push_back(name.c_str());
  auto values = session.Run(
    Ort::RunOptions{nullptr}, input_names.data(), input_values.data(), input_values.size(),
    output_names.data(), output_names.size());
  Outputs result;
  for (size_t i = 0; i < values.size(); ++i) {
    auto info = values[i].GetTensorTypeAndShapeInfo();
    const std::string name = output_names[i];
    require(
      info.GetElementType() == ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT,
      "Nonfloat model output: " + name);
    require(info.GetShape() == expected.at(name), "Output shape mismatch: " + stage + "/" + name);
    const auto * data = values[i].GetTensorData<float>();
    Tensor tensor{info.GetShape(), {data, data + info.GetElementCount()}};
    require(
      std::all_of(
        tensor.values.begin(), tensor.values.end(), [](float v) { return std::isfinite(v); }),
      "Nonfinite model output: " + stage + "/" + name);
    result.emplace(name, std::move(tensor));
  }
  auto profile = session.EndProfilingAllocated(allocator);
  std::ifstream stream(profile.get());
  require(bool(stream), "Missing actual-model profile");
  const auto events = nlohmann::json::parse(stream);
  require(events.is_array(), "Profile is not an event array");
  const std::string requested = provider == "cpu"    ? "CPUExecutionProvider"
                                : provider == "cuda" ? "CUDAExecutionProvider"
                                                     : "TensorrtExecutionProvider";
  std::map<std::string, size_t> nodes;
  size_t selected_compute = 0;
  for (const auto & event : events) {
    if (!event.contains("args")) continue;
    const auto & args = event.at("args");
    if (!args.contains("provider") || !args.contains("op_name")) continue;
    const auto ep = args.at("provider").get<std::string>();
    const auto op = args.at("op_name").get<std::string>();
    ++nodes[ep];
    const bool helper =
      op.find("Memcpy") != std::string::npos || op == "Shape" || op == "Size" || op == "Identity";
    if (ep == requested && !helper) ++selected_compute;
  }
  std::cout << "stage=" << stage << " provider=" << requested << " model=" << model
            << " compute_events=" << selected_compute << " assignments=";
  for (const auto & [ep, n] : nodes) std::cout << ep << ':' << n << ' ';
  std::cout << " profile=" << profile.get() << '\n';
  require(selected_compute > 0, "No selected-provider compute in actual model: " + stage);
  return result;
}

void compare(const Outputs & reference, const Outputs & actual, const std::string & stage)
{
  // This compares isolated deterministic FP32 graph inputs, not stochastic planner trajectories.
  for (const auto & [name, tensor] : reference) {
    const auto & got = actual.at(name);
    require(got.shape == tensor.shape, "Comparison shape mismatch");
    double max_abs = 0.0;
    double max_scaled = 0.0;
    for (size_t i = 0; i < tensor.values.size(); ++i) {
      const double error = std::abs(double(got.values[i]) - tensor.values[i]);
      max_abs = std::max(max_abs, error);
      max_scaled = std::max(max_scaled, error / (1.0 + std::abs(double(tensor.values[i]))));
    }
    std::cout << "stage=" << stage << " output=" << name << " max_abs=" << max_abs
              << " max_scaled=" << max_scaled << '\n';
    // No upstream cross-provider tolerance is specified; report rather than invent a quality gate.
  }
}

TEST(ActualOnnxModels, PreprocessesSceneAndProfilesEveryStage)
{
  const char * selected = std::getenv("ORT_TEST_PROVIDER");
  const std::string provider = selected ? selected : "cpu";
  ASSERT_TRUE(provider == "cpu" || provider == "cuda" || provider == "tensorrt");
  std::cout << "ORT=" << OrtGetApiBase()->GetVersionString() << " API=" << ORT_API_VERSION << '\n'
            << Ort::GetApi().GetBuildInfoString() << '\n';
  dt::Weights weights;
  const auto p = dt::parameters("multi_step", weights.path);
  dp::DiffusionPlannerCore core(p, dt::vehicle);
  dt::Scene scene;
  core.set_map(scene.map);
  scene.odometry->header.stamp = rclcpp::Time(10, 0);
  const auto context = core.create_frame_context(
    scene.odometry, scene.acceleration, scene.objects, {}, scene.indicators, scene.route,
    rclcpp::Time(10, 0));
  ASSERT_TRUE(context);
  const auto inputs = core.create_input_data(*context);
  const auto masks = speed_masks(inputs);
  const auto model = [&](const std::string & file) { return (weights.path / file).string(); };
  const auto check = [&](
                       const std::string & stage, const std::string & file, const Floats & x,
                       const Bools & b, const Shapes & shapes) {
    const auto reference =
      run_stage(stage, "cpu", model(file), p.plugins_path, x, b, shapes, "reference");
    const auto actual =
      run_stage(stage, provider, model(file), p.plugins_path, x, b, shapes, "selected");
    compare(reference, actual, stage);
    return reference;
  };
  ASSERT_NO_THROW(([&] {
    check(
      "single", p.single_step_model_filename, inputs, masks,
      {{"prediction", {1, dp::MAX_NUM_AGENTS, dp::OUTPUT_T, dp::POSE_DIM}},
       {"turn_indicator_logit", {1, dp::TURN_INDICATOR_OUTPUT_DIM}}});
    const auto encoded = check(
      "encoder", p.encoder_model_filename, inputs, masks,
      {{"encoding", {1, dp::ENCODING_TOKEN_NUM, dp::HIDDEN_DIM}}});
    const Floats decoder_inputs{
      {"encoding", encoded.at("encoding").values},
      {"sampled_trajectories", inputs.at("sampled_trajectories")},
      {"neighbor_agents_past", inputs.at("neighbor_agents_past")},
      {"diffusion_time", std::vector<float>(dp::MAX_NUM_AGENTS * (dp::OUTPUT_T + 1), 0.5F)}};
    const auto decoded = check(
      "decoder", p.decoder_model_filename, decoder_inputs, {},
      {{"model_output", {1, dp::MAX_NUM_AGENTS, dp::OUTPUT_T + 1, dp::POSE_DIM}}});
    check(
      "indicator", p.turn_indicator_model_filename,
      {{"encoding", encoded.at("encoding").values},
       {"final_x0", decoded.at("model_output").values}},
      {}, {{"turn_indicator_logit", {1, dp::TURN_INDICATOR_OUTPUT_DIM}}});
  }()));
  EXPECT_EQ(
    std::distance(dt::fs::directory_iterator(weights.path), dt::fs::directory_iterator{}), 5);
}
}  // namespace

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  rclcpp::init(argc, argv);
  const auto result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
