#include "native_cloud.hpp"

#include <agnocast/agnocast.hpp>
#include <agnocast/agnocast_callback_isolated_executor.hpp>
#include <agnocast/bridge/agnocast_bridge_loader.hpp>
#include <rclcpp/serialization.hpp>

#include <sensor_msgs/msg/point_cloud2.hpp>

#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <thread>

using Msg = sensor_msgs::msg::PointCloud2;
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;

int main(int argc, char ** argv)
{
  std::string role = argv[1], mode = argv[2], dir = argv[3];
  const bool burst = argc == 6;
  const int lane = burst ? std::stoi(argv[5]) : 0;
  const int points = burst ? std::stoi(argv[4]) : 32768;
  const int bytes = points * 16;
  const std::string frame = burst ? "lidar_" + std::to_string(lane) : "lidar";
  const std::string topic = burst ? "/points_" + std::to_string(lane) : "/recorder_points";
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("recorder_" + role);
  auto qos = rclcpp::QoS(10).reliable();
  auto touch = [&](std::string flag) {
    std::ofstream file(dir + "/" + flag);
    file << "1";
  };
  if (role == "bridge") {
    if (mode == "native_cpu") {
      auto pub = node->create_generic_publisher(
        topic, "sensor_msgs/msg/PointCloud2",
        rclcpp::QoS(agnocast::DEFAULT_QOS_DEPTH).reliable().transient_local());
      auto group = node->create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive, false);
      agnocast::SubscriptionOptions opts;
      opts.callback_group = group;
      opts.ignore_local_publications = true;
      rclcpp::Serialization<Msg> codec;
      auto sub = std::make_shared<agnocast::Subscription<Msg>>(
        node.get(), topic, qos,
        [&](native_sync::Loan loan) {
          auto cpu = native_sync::cpu_copy(std::move(loan));
          rclcpp::SerializedMessage data;
          codec.serialize_message(cpu.get(), &data);
          pub->publish(data);
        },
        opts, agnocast::SubscriptionRole::BridgeInternal);
      agnocast::CallbackIsolatedAgnocastExecutor exec;
      exec.add_callback_group(group, node->get_node_base_interface());
      touch("bridge-ready");
      exec.spin();
      return 0;
    }
    agnocast::BridgeLoader loader(node->get_logger());
    auto entity = loader.create_a2r_pubsub_bridge(node, topic, "sensor_msgs/msg/PointCloud2", qos);
    agnocast::CallbackIsolatedAgnocastExecutor exec;
    exec.add_callback_group(entity.callback_group, node->get_node_base_interface());
    touch("bridge-ready");
    exec.spin();
  } else if (role == "writer") {
    Msg msg;
    msg.width = points;
    msg.height = 1;
    msg.point_step = 16;
    msg.row_step = bytes;
    msg.is_dense = true;
    for (auto name : {"x", "y", "z", "intensity"}) {
      sensor_msgs::msg::PointField f;
      f.name = name;
      f.count = 1;
      f.datatype = 7;
      f.offset = 4 * msg.fields.size();
      msg.fields.push_back(f);
    }
    msg.data.resize(bytes);
    auto run = [&](auto publish) {
      touch("writer-ready");
      const int ends[] = {60, 140, 160, 200};
      int seq = 0;
      Clock::time_point first;
      for (int phase = 0; phase < 4; ++phase) {
        while (!std::filesystem::exists(dir + "/go" + std::to_string(phase))) {
          if (!rclcpp::ok()) return;
          std::this_thread::sleep_for(2ms);
        }
        if (burst) {
          int64_t ns;
          if (!(std::ifstream(dir + "/go0") >> ns)) throw std::runtime_error("missing start time");
          first = Clock::time_point(std::chrono::nanoseconds(ns));
        }
        for (; seq < (burst ? 60 : ends[phase]); ++seq) {
          uint32_t word = 0x3f000000U + lane * 1024 + seq;
          auto * p = msg.data.data();
          for (int j = 0; j < bytes; j += 4) std::memcpy(p + j, &word, 4);
          if (burst) std::this_thread::sleep_until(first + seq * 100ms);
          auto ns =
            std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now().time_since_epoch())
              .count();
          msg.header.frame_id = frame;
          msg.header.stamp.sec = ns / 1000000000;
          msg.header.stamp.nanosec = ns % 1000000000;
          publish(msg);
          if (!burst) std::this_thread::sleep_for(20ms);
        }
        touch("done" + std::to_string(phase));
        if (burst) {
          // A running LiDAR keeps its publisher alive while consumers drain the last scan.
          while (rclcpp::ok()) std::this_thread::sleep_for(50ms);
          return;
        }
      }
    };
    if (mode == "native") {
      agnocast::Publisher<Msg> pub(
        node.get(), topic, qos, {}, agnocast::PublisherRole::AgnocastOnly);
      run([&](Msg & m) {
        auto loan = pub.borrow_loaned_message();
        *loan = m;
        pub.publish(std::move(loan));
      });
    } else {
      auto pub = node->create_publisher<Msg>(topic, qos);
      run([&](Msg & m) { pub->publish(m); });
    }
  } else {
    auto take = [&](const Msg & m, const std::vector<uint8_t> & data) {
      auto now =
        std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now().time_since_epoch())
          .count();
      if (data.size() != bytes || m.width != points || m.fields.size() != 4 || m.header.frame_id != frame) std::abort();
      uint32_t word;
      std::memcpy(&word, data.data(), 4);
      for (int j = 4; j < bytes; j += 4)
        if (std::memcmp(&word, data.data() + j, 4)) std::abort();
      std::printf(
        "sample %u %ld\n", word - 0x3f000000U - lane * 1024,
        long(now - int64_t(m.header.stamp.sec) * 1000000000 - m.header.stamp.nanosec));
      std::fflush(stdout);
    };
    if (mode == "native") {
      agnocast::CallbackIsolatedAgnocastExecutor exec;
      auto sub = std::make_shared<agnocast::Subscription<Msg>>(
        node.get(), topic, qos,
        [&](agnocast::ipc_shared_ptr<const Msg> m) {
          take(*m, static_cast<const std::vector<uint8_t> &>(m->data));
        },
        agnocast::SubscriptionOptions{}, agnocast::SubscriptionRole::AgnocastOnly);
      exec.add_node(node);
      touch(role + "-ready");
      exec.spin();
    } else {
      auto sub = node->create_subscription<Msg>(topic, qos, [&](Msg::ConstSharedPtr m) {
        take(*m, static_cast<const std::vector<uint8_t> &>(m->data));
      });
      touch(role + "-ready");
      rclcpp::spin(node);
    }
  }
}
