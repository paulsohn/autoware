// Copyright 2026 Taeseung Sohn
// SPDX-License-Identifier: Apache-2.0
#include <ament_index_cpp/get_package_share_path.hpp>
#include <autoware/lanelet2_utils/conversion.hpp>
#include <autoware/simpl_prediction/archetype/agent.hpp>
#include <autoware/simpl_prediction/archetype/map.hpp>
#include <autoware/simpl_prediction/archetype/polyline.hpp>
#include <autoware/simpl_prediction/processing/postprocessor.hpp>
#include <autoware/simpl_prediction/processing/preprocessor.hpp>
#include <autoware/simpl_prediction/simpl_node.hpp>
#include <autoware/simpl_prediction/trt_simpl.hpp>
#include <rclcpp/rclcpp.hpp>

#include <gtest/gtest.h>
#include <lanelet2_core/LaneletMap.h>
#include <lanelet2_core/primitives/Lanelet.h>
#include <lanelet2_core/primitives/LineString.h>
#include <lanelet2_core/primitives/Point.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <memory>
#include <optional>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

namespace sp = autoware::simpl_prediction;
namespace fs = std::filesystem;
using namespace std::chrono_literals;

namespace
{
const std::vector<std::string> labels{
  "VEHICLE", "PEDESTRIAN", "MOTORCYCLIST", "CYCLIST", "LARGE_VEHICLE"};

fs::path engine_path()
{
  const fs::path directory = fs::path(std::getenv("TEST_TMPDIR")) / "engine-cache";
  fs::create_directories(directory);
  return directory / "simpl.engine";
}

class ReadOnlyModel
{
public:
  ReadOnlyModel()
  {
    directory = fs::path(std::getenv("TEST_TMPDIR")) / "weights";
    fs::create_directories(directory);
    const auto source =
      ament_index_cpp::get_package_share_path("autoware_simpl_prediction_models") / "simpl.onnx";
    fs::copy_file(source, path(), fs::copy_options::overwrite_existing);
    fs::permissions(directory, fs::perms::owner_read | fs::perms::owner_exec);
  }
  ~ReadOnlyModel() { fs::permissions(directory, fs::perms::owner_all); }
  fs::path path() const { return directory / "simpl.onnx"; }
  fs::path directory;
};

sp::SimplNode::TrackedObject tracked_object()
{
  sp::SimplNode::TrackedObject object;
  object.object_id.uuid[0] = 42;
  object.kinematics.pose_with_covariance.pose.position.x = 12.0;
  object.kinematics.pose_with_covariance.pose.orientation.w = 1.0;
  object.kinematics.twist_with_covariance.twist.linear.x = 2.0;
  object.shape.type = sp::SimplNode::Shape::BOUNDING_BOX;
  object.shape.dimensions.x = 4.0;
  object.shape.dimensions.y = 1.8;
  object.shape.dimensions.z = 1.5;
  sp::SimplNode::ObjectClassification classification;
  classification.label = sp::SimplNode::ObjectClassification::CAR;
  classification.probability = 1.0;
  object.classification.push_back(classification);
  return object;
}

void verify_prediction(const sp::SimplNode::PredictedObjects & message)
{
  ASSERT_EQ(message.header.frame_id, "map");
  ASSERT_EQ(message.objects.size(), 1U);
  const auto & object = message.objects.front();
  EXPECT_EQ(object.object_id.uuid[0], 42);
  ASSERT_FALSE(object.kinematics.predicted_paths.empty());
  EXPECT_LE(object.kinematics.predicted_paths.size(), 6U);
  for (const auto & path : object.kinematics.predicted_paths) {
    EXPECT_TRUE(std::isfinite(path.confidence));
    EXPECT_GE(path.confidence, 0.15);
    EXPECT_LE(path.confidence, 1.0);
    ASSERT_EQ(path.path.size(), 81U);
    EXPECT_EQ(path.time_step.sec, 0);
    EXPECT_EQ(path.time_step.nanosec, 100000000U);
    for (const auto & pose : path.path) {
      EXPECT_TRUE(std::isfinite(pose.position.x));
      EXPECT_TRUE(std::isfinite(pose.position.y));
      EXPECT_TRUE(std::isfinite(pose.orientation.w));
    }
  }
}

TEST(SimplTensorRT, BuildsFromReadOnlyModelInfersHistoryAndReloadsCache)
{
  ReadOnlyModel model;
  const auto engine = engine_path();
  const autoware::tensorrt_common::TrtCommonConfig config(
    model.path().string(), "fp32", engine.string(), 1ULL << 60U);
  sp::processing::PreProcessor preprocess(
    sp::archetype::to_label_ids(labels), 50, 8, 300, 10, 150.0, 5.0);
  sp::processing::PostProcessor postprocess(6, 80, 0.15);
  sp::archetype::AgentState state{12.0, 0.0, 0.0, 0.0, 2.0, 0.0, true};
  sp::archetype::AgentState ego{0.0, 0.0, 0.0, 0.0, 0.0, 0.0, true};
  sp::archetype::AgentHistory history("car", sp::archetype::AgentLabel::VEHICLE, 8, state);
  std::vector<sp::archetype::MapPoint> map_points;
  for (int x = 0; x <= 40; x += 2) {
    map_points.emplace_back(x, 0.0, 0.0, sp::archetype::MapLabel::ROADWAY);
  }
  const std::vector<sp::archetype::Polyline> polylines{sp::archetype::Polyline(0, map_points)};
  {
    sp::TrtSimpl detector(config);
    for (int frame = 0; frame < 3; ++frame) {
      state.x += 0.2;
      history.update(state);
      const auto [agents, map, rpe] = preprocess.process({history}, polylines, ego);
      ASSERT_EQ(agents.tensor.size(), 50U * 12U * 8U);
      ASSERT_EQ(map.tensor.size(), 300U * 10U * 4U);
      ASSERT_EQ(rpe.size(), 350U * 350U * 5U);
      ASSERT_TRUE(
        std::any_of(map.tensor.data(), map.tensor.data() + map.tensor.size(), [](float value) {
          return value != 0.0F;
        }));
      ASSERT_EQ(agents.agent_ids.size(), 1U);
      const auto [scores, trajectories] =
        detector.do_inference(agents.tensor, map.tensor, rpe).unwrap();
      ASSERT_EQ(scores.size(), 50U * 6U);
      ASSERT_EQ(trajectories.size(), 50U * 6U * 80U * 4U);
      ASSERT_TRUE(std::all_of(scores.begin(), scores.begin() + 6, [](float value) {
        return std::isfinite(value);
      }));
      ASSERT_TRUE(
        std::all_of(trajectories.begin(), trajectories.begin() + 6 * 80 * 4, [](float value) {
          return std::isfinite(value);
        }));
      auto object = tracked_object();
      object.kinematics.pose_with_covariance.pose.position.x = state.x;
      std_msgs::msg::Header header;
      header.frame_id = "map";
      const auto output =
        postprocess.process(scores, trajectories, agents.agent_ids, header, {{"car", object}});
      verify_prediction(output);
    }
  }
  ASSERT_TRUE(fs::is_regular_file(engine));
  const auto size = fs::file_size(engine);
  const auto modified = fs::last_write_time(engine);
  EXPECT_GT(size, 0U);
  {
    sp::TrtSimpl reloaded(config);
    const auto [agents, map, rpe] = preprocess.process({history}, polylines, ego);
    const auto [scores, trajectories] =
      reloaded.do_inference(agents.tensor, map.tensor, rpe).unwrap();
    EXPECT_EQ(scores.size(), 50U * 6U);
    EXPECT_EQ(trajectories.size(), 50U * 6U * 80U * 4U);
  }
  EXPECT_EQ(fs::file_size(engine), size);
  EXPECT_EQ(fs::last_write_time(engine), modified);
  EXPECT_FALSE(fs::exists(model.directory / "simpl.engine"));
  EXPECT_FALSE(fs::exists(model.directory / "simpl.json"));
}

TEST(SimplNode, PublishesPredictionsAndRemovesMissingAgents)
{
  ReadOnlyModel model;
  rclcpp::NodeOptions options;
  options.parameter_overrides(
    {{"detector.onnx_path", model.path().string()},
     {"detector.engine_path", engine_path().string()},
     {"detector.precision", "fp32"},
     {"preprocess.labels", labels},
     {"preprocess.max_num_agent", 50},
     {"preprocess.num_past", 8},
     {"preprocess.max_num_polyline", 300},
     {"preprocess.max_num_point", 10},
     {"preprocess.polyline_range_distance", 150.0},
     {"preprocess.polyline_break_distance", 5.0},
     {"postprocess.num_mode", 6},
     {"postprocess.num_future", 80},
     {"postprocess.score_threshold", 0.15},
     {"build_only", false}});
  auto predictor = std::make_shared<sp::SimplNode>(options);
  auto peer = std::make_shared<rclcpp::Node>("simpl_runtime_peer");
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(predictor);
  executor.add_node(peer);
  auto objects = peer->create_publisher<sp::SimplNode::TrackedObjects>("/simpl/input/objects", 1);
  auto odometry =
    peer->create_publisher<nav_msgs::msg::Odometry>("/localization/kinematic_state", 1);
  auto map_publisher = peer->create_publisher<sp::SimplNode::LaneletMapBin>(
    "/simpl/input/vector_map", rclcpp::QoS(1).transient_local());
  auto map = std::make_shared<lanelet::LaneletMap>();
  lanelet::LineString3d left(lanelet::utils::getId(), {});
  lanelet::LineString3d right(lanelet::utils::getId(), {});
  for (int x = 0; x <= 100; x += 2) {
    left.push_back(lanelet::Point3d(lanelet::utils::getId(), x, 2.0, 0.0));
    right.push_back(lanelet::Point3d(lanelet::utils::getId(), x, -2.0, 0.0));
  }
  left.setAttribute("type", "line_thin");
  right.setAttribute("type", "line_thin");
  lanelet::Lanelet lane(lanelet::utils::getId(), left, right);
  lane.setAttribute("subtype", "road");
  map->add(lane);
  const auto map_bin = autoware::experimental::lanelet2_utils::to_autoware_map_msgs(map);
  std::optional<sp::SimplNode::PredictedObjects> received;
  auto subscription = peer->create_subscription<sp::SimplNode::PredictedObjects>(
    "/simpl/output/objects", 1,
    [&](const sp::SimplNode::PredictedObjects & message) { received = message; });
  auto publish_until = [&](bool with_agent, bool expect_empty) {
    received.reset();
    const auto deadline = std::chrono::steady_clock::now() + 20s;
    while (std::chrono::steady_clock::now() < deadline) {
      nav_msgs::msg::Odometry ego;
      ego.header.frame_id = "map";
      ego.header.stamp = peer->now();
      ego.pose.pose.orientation.w = 1.0;
      odometry->publish(ego);
      map_publisher->publish(map_bin);
      sp::SimplNode::TrackedObjects input;
      input.header = ego.header;
      if (with_agent) input.objects.push_back(tracked_object());
      objects->publish(input);
      executor.spin_some();
      if (received && received->objects.empty() == expect_empty) return true;
      std::this_thread::sleep_for(100ms);
    }
    return false;
  };
  ASSERT_TRUE(publish_until(true, false));
  verify_prediction(*received);
  ASSERT_TRUE(publish_until(false, true));
  EXPECT_TRUE(received->objects.empty());
  executor.remove_node(predictor);
  executor.remove_node(peer);
}
}  // namespace

int main(int argc, char ** argv)
{
  ::testing::InitGoogleTest(&argc, argv);
  rclcpp::init(argc, argv);
  const int result = RUN_ALL_TESTS();
  rclcpp::shutdown();
  return result;
}
