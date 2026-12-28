#include <chrono>
#include <cstring>
#include <diagnostic_msgs/msg/diagnostic_array.hpp>
#include <fstream>
#include <iostream>
#include <tf2_ros/static_transform_broadcaster.hpp>

#include "autoware/obstacle_collision_checker/obstacle_collision_checker_node.hpp"

using namespace std::chrono_literals;
using namespace autoware::obstacle_collision_checker;
using Cloud = sensor_msgs::msg::PointCloud2;
using Traj = autoware_planning_msgs::msg::Trajectory;
using Odom = nav_msgs::msg::Odometry;
using Diag = diagnostic_msgs::msg::DiagnosticArray;
using Clock = std::chrono::steady_clock;
void check(bool ok, const char* why) {
  if (!ok) throw std::runtime_error(why);
}

int main(int argc, char** argv) {
  rclcpp::init(argc, argv);
  auto opt = rclcpp::NodeOptions().use_intra_process_comms(true);
  auto s = std::make_shared<rclcpp::Node>("cloud_fixture", opt);
  tf2_ros::StaticTransformBroadcaster tf(s);
  geometry_msgs::msg::TransformStamped tr;
  tr.header.frame_id = "map";
  tr.child_frame_id = "base_link";
  tr.transform.rotation.w = 1;
  tr.header.stamp = s->now();
  tf.sendTransform(tr);
  for (auto [key, value] : std::map<std::string, double>{{"wheel_radius", .3},
                                                         {"wheel_width", .2},
                                                         {"wheel_base", 2.7},
                                                         {"wheel_tread", 1.5},
                                                         {"front_overhang", 1.0},
                                                         {"rear_overhang", 1.0},
                                                         {"left_overhang", .1},
                                                         {"right_overhang", .1},
                                                         {"vehicle_height", 1.7},
                                                         {"max_steer_angle", .6},
                                                         {"update_rate", 10},
                                                         {"delay_time", .2},
                                                         {"footprint_margin", .1},
                                                         {"max_deceleration", 2.0},
                                                         {"resample_interval", .5},
                                                         {"search_radius", 5}})
    opt.append_parameter_override(key, value);
  auto node = std::make_shared<ObstacleCollisionCheckerNode>(opt);
  auto pub = s->create_publisher<Cloud>("/input/obstacle_pointcloud", rclcpp::SensorDataQoS());
  auto ref = s->create_publisher<Traj>("/input/reference_trajectory", 1);
  auto pred = s->create_publisher<Traj>("/input/predicted_trajectory", 1);
  auto odom = s->create_publisher<Odom>("/input/odometry", 1);
  int diag = -1;
  auto diagnostics = s->create_subscription<Diag>("/diagnostics", 10, [&](Diag::ConstSharedPtr d) {
    for (auto& stat : d->status)
      if (stat.name.find("obstacle_collision_checker") != std::string::npos &&
          (stat.message == "vehicle will collide with obstacles" || stat.message == "OK"))
        diag = stat.level;
  });
  Cloud::ConstSharedPtr view;
  Cloud::UniquePtr edit;
  auto reader =
      s->create_subscription<Cloud>("/input/obstacle_pointcloud", rclcpp::SensorDataQoS(),
                                    [&](Cloud::ConstSharedPtr m) { view = std::move(m); });
  auto owner = s->create_subscription<Cloud>("/input/obstacle_pointcloud", rclcpp::SensorDataQoS(),
                                             [&](Cloud::UniquePtr m) {
                                               m->data[0] ^= 1;
                                               edit = std::move(m);
                                             });
  rclcpp::executors::SingleThreadedExecutor ex;
  ex.add_node(node);
  ex.add_node(s);
  check(pub->get_intra_process_subscription_count() == 3, "fanout");
  Traj trajectory;
  trajectory.header.frame_id = "map";
  for (int i = 0; i < 25; ++i) {
    trajectory.points.emplace_back();
    trajectory.points.back().pose.position.x = i;
    trajectory.points.back().pose.orientation.w = 1;
  }
  Odom o;
  o.twist.twist.linear.x = 5;
  odom->publish(o);
  ref->publish(trajectory);
  pred->publish(trajectory);
  ex.spin_all(100ms);
  auto make = [](int bytes) {
    auto m = std::make_unique<Cloud>();
    m->header.frame_id = "base_link";
    m->height = 1;
    m->point_step = 16;
    m->row_step = bytes;
    m->width = bytes / 16;
    m->is_dense = true;
    for (std::string key : {"x", "y", "z"}) {
      sensor_msgs::msg::PointField f;
      f.name = key;
      f.datatype = f.FLOAT32;
      f.count = 1;
      f.offset = 4 * m->fields.size();
      m->fields.push_back(f);
    }
    m->data.resize(bytes);
    return m;
  };
  auto control = [&](bool collision) {
    auto m = make(16);
    float point[4] = {2, collision ? 0.f : 30.f, 0, 0};
    std::memcpy(m->data.data(), point, 16);
    pub->publish(std::move(m));
    ex.spin_all(50ms);
    diag = -1;
    auto deadline = Clock::now() + 3s;
    while (diag != (collision ? 2 : 0)) {
      check(Clock::now() < deadline, "collision verdict");
      ex.spin_once(50ms);
    }
  };
  control(false);
  control(true);
  std::ifstream index("/probe/scans"), clouds("/road/clouds.bin", std::ios::binary);
  std::vector<double> pubtimes, drain;
  size_t shared = 0;
  long offset, size;
  std::string verdicts;
  while (index >> offset >> size) {
    auto m = make(size);
    clouds.seekg(offset);
    clouds.read(reinterpret_cast<char*>(m->data.data()), size);
    check(clouds.good(), "scan");
    const auto initial = m->data[0];
    m->header.stamp = s->now();
    view.reset();
    edit.reset();
    auto start = Clock::now();
    pub->publish(std::move(m));
    auto sent = Clock::now();
    ex.spin_all(100ms);
    auto end = Clock::now();
    check(view && edit && view->data[0] == initial && edit->data[0] != initial, "isolation");
    shared += view.use_count() > 1;
    if (std::string(argv[1]) == "verify") {
      diag = -1;
      auto deadline = Clock::now() + 2s;
      while (diag < 0) {
        check(Clock::now() < deadline, "waiting for diagnostic");
        ex.spin_once(50ms);
      }
      check(diag == 0 || diag == 2, "unexpected diagnostic");
      verdicts += char('0' + diag);
    }
    pubtimes.push_back(std::chrono::duration<double, std::micro>(sent - start).count());
    drain.push_back(std::chrono::duration<double, std::micro>(end - start).count());
  }
  check(pubtimes.size() == 120, "scan count");
  control(false);
  control(true);
  if (!verdicts.empty()) std::cout << "verdicts," << verdicts << std::endl;
  std::cout << "cloud," << argv[1] << "," << shared;
  for (auto& v : {&pubtimes, &drain}) {
    std::sort(v->begin(), v->end());
    std::cout << "," << v->at(60) << "," << v->at(113);
  }
  std::cout << std::endl;
  rclcpp::shutdown();
}
