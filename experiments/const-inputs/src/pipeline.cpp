#include <algorithm>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iostream>
#include <set>
#include <thread>

#include "autoware/kinematic_evaluator/kinematic_evaluator_node.hpp"
#include "detected_to_predicted_objects_converter.hpp"

using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
using D = autoware_perception_msgs::msg::DetectedObjects;
using P = autoware_perception_msgs::msg::PredictedObjects;
using O = nav_msgs::msg::Odometry;
using A = diagnostic_msgs::msg::DiagnosticArray;
void check(bool ok, const char* s) {
  if (!ok) throw std::runtime_error(s);
}

template <class I, class R>
void run(int round, int count, std::string mode) {
  constexpr bool objects = std::is_same_v<I, D>;
  bool ipc = mode != "rmw";
  bool mixed = mode == "mixed";
  auto options = rclcpp::NodeOptions().use_intra_process_comms(ipc);
  auto source = std::make_shared<rclcpp::Node>("source", options);
  rclcpp::Node::SharedPtr target;
  if constexpr (objects)
    target = std::make_shared<
        autoware::perception_objects_converter::DetectedToPredictedObjectsConverter>(options);
  else {
    options.append_parameter_override("output_file", std::string{});
    options.append_parameter_override("selected_metrics",
                                      std::vector<std::string>{"velocity_stats"});
    target = std::make_shared<autoware::kinematic_diagnostics::KinematicEvaluatorNode>(options);
  }
  auto input = objects ? "/input/detected_objects" : "/kinematic_evaluator/input/twist";
  auto output = objects ? "/output/predicted_objects" : "/kinematic_evaluator/metrics";
  auto pub = source->create_publisher<I>(input, 10);
  typename R::ConstSharedPtr result;
  Clock::time_point end;
  auto sink = source->create_subscription<R>(
      output, 10, [&](typename R::ConstSharedPtr msg, const rclcpp::MessageInfo& info) {
        end = Clock::now();
        check(info.get_rmw_message_info().from_intra_process == ipc && !result,
              "result route or duplicate");
        result = std::move(msg);
      });
  typename I::ConstSharedPtr read;
  typename I::UniquePtr edit;
  typename rclcpp::Subscription<I>::SharedPtr observer, editor;
  if (mixed) {
    observer = source->create_subscription<I>(input, 10, [&](typename I::ConstSharedPtr msg) {
      check(!read, "duplicate");
      read = std::move(msg);
    });
    editor = source->create_subscription<I>(input, 10, [&](typename I::UniquePtr msg) {
      check(!edit, "duplicate");
      if constexpr (objects)
        msg->objects.at(0).existence_probability = 0;
      else
        msg->twist.twist.linear.x = -100;
      edit = std::move(msg);
    });
  }
  rclcpp::executors::SingleThreadedExecutor exec;
  exec.add_node(target);
  exec.add_node(source);
  auto ready = Clock::now() + 5s;
  while (pub->get_subscription_count() != (mixed ? 3u : 1u) || sink->get_publisher_count() != 1) {
    check(Clock::now() < ready, "discovery timeout");
    std::this_thread::sleep_for(1ms);
  }
  if (ipc) check(pub->get_intra_process_subscription_count() == (mixed ? 3u : 1u), "input route");
  std::vector<double> times, send;
  int n = std::getenv("SMALL_ONLY") ? 1200 : (count > 100 ? 160 : 400);
  for (int seq = 1; seq <= n + 30; ++seq) {
    auto m = std::make_unique<I>();
    m->header.stamp.sec = seq;
    m->header.frame_id = "base_link";
    if constexpr (objects) {
      m->objects.resize(count);
      for (int i = 0; i < count; ++i) {
        auto& obj = m->objects[i];
        obj.existence_probability = .75f;
        obj.classification.resize(1);
        obj.classification[0].label = 1;
        obj.shape.footprint.points.resize(4);
        obj.shape.footprint.points[2].x = i;
        obj.kinematics.pose_with_covariance.pose.position.x = i + seq;
        obj.kinematics.has_twist = true;
        obj.kinematics.twist_with_covariance.twist.linear.x = 5;
      }
    } else
      m->twist.twist.linear.x = seq;
    auto start = Clock::now();
    pub->publish(std::move(m));
    auto sent = Clock::now();
    while (!result || (mixed && (!read || !edit))) {
      check(Clock::now() - start < 2s, "timeout");
      exec.spin_once(100ms);
    }
    if (mixed) check(read.get() != edit.get() && read->header.stamp.sec == seq, "reader isolation");
    if constexpr (objects) {
      check(result->header.stamp.sec == seq && result->header.frame_id == "base_link" &&
                result->objects.size() == size_t(count),
            "header or length");
      for (int i = 0; i < count; ++i) {
        const auto& obj = result->objects[i];
        check(obj.existence_probability == .75f && obj.classification.at(0).label == 1 &&
                  obj.shape.footprint.points.at(2).x == i &&
                  obj.kinematics.initial_pose_with_covariance.pose.position.x == i + seq &&
                  obj.kinematics.initial_twist_with_covariance.twist.linear.x == 5,
              "conversion");
      }
      if (mixed) check(read->objects.at(0).existence_probability == .75f, "reader");
    } else {
      const auto& v = result->status.at(0).values;
      check(std::stod(v.at(0).value) == 1 && std::stod(v.at(1).value) == seq &&
                std::stod(v.at(2).value) == (seq + 1) * 0.5,
            "statistics");
      if (mixed) check(read->twist.twist.linear.x == seq, "reader");
    }
    if (seq > 30) {
      times.push_back(std::chrono::duration<double, std::micro>(end - start).count());
      send.push_back(std::chrono::duration<double, std::micro>(sent - start).count());
    }
    result.reset();
    read.reset();
    edit.reset();
  }
  std::cout << "sample," << round << "," << mode << "," << count << "," << n;
  for (auto* v : {&send, &times}) {
    std::sort(v->begin(), v->end());
    std::cout << "," << v->at(n / 2) << "," << v->at(95 * n / 100 - 1);
  }
  std::cout << std::endl;
}

int main(int argc, char** argv) {
  int round = std::stoi(argv[1]);
  rclcpp::init(argc, argv);
  if (std::getenv("SMALL_ONLY")) {
    run<D, P>(round, 32, "single");
    rclcpp::shutdown();
    return 0;
  }
  for (auto mode : {"single", "mixed", "rmw"}) {
    if (!std::getenv("ODOM_ONLY")) {
      run<D, P>(round, 32, mode);
      run<D, P>(round, 256, mode);
    }
    run<O, A>(round, 0, mode);
  }
  rclcpp::shutdown();
}
