#include <agnocast_buffer/agnocast_buffer.hpp>
#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_utils.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <array>
#include <fstream>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Image = sensor_msgs::msg::Image;
using View = std::shared_ptr<const std::vector<uint8_t>>;
constexpr size_t MiB = 1u << 20;
void require(bool ok, const char * why) {
  if (!ok) throw std::runtime_error(why);
}
#include "snapshot.hpp"

void lane(rclcpp::Node & node, int id, int cycle, View & last, int stride) {
  rclcpp::SubscriptionOptions options;
  options.acceptable_buffer_backends = agnocast_buffer::backend;
  const auto name = "lane_" + std::to_string(id);
  const auto qos = rclcpp::QoS(1);
  for (int i = 0; i < 32; ++i) {
    auto sub = node.create_subscription<Image>(name, qos, [](const Image &){}, options);
    auto pub = node.create_publisher<Image>(name, qos);
    const uint8_t marker = cycle + id + i;
    const size_t bytes = i == 31 && cycle % 10 == 0 ? MiB : 4096;
    View view;
    {
      Image msg, received;
      msg.data.resize(bytes, marker);
      pub->publish(msg);
      rclcpp::MessageInfo info;
      auto deadline = std::chrono::steady_clock::now() + 5s;
      while (!sub->take(received, info)) {
        require(std::chrono::steady_clock::now() < deadline, "take timed out");
        std::this_thread::sleep_for(1ms);
      }
      view = agnocast_buffer::try_share(received.data);
    }
    require(view && view->size() == bytes && view->front() == marker, "bad view");
    if (!stride || (i + 1) % stride) view.reset();
    pub.reset();
    sub.reset();
    if (view) require(view->back() == marker, "invalid after teardown");
    if (i == 31) last = std::move(view);
  }
}

int main(int argc, char ** argv) {
  require(argc == 4, "cycles, expected capability and late-return stride");
  int cycles = std::stoi(argv[1]);
  int stride = std::stoi(argv[3]);
  bool patched = std::stoi(argv[2]);
  require((ioctl(agnocast::agnocast_fd, AGNOCAST_HAS_DEFERRED_HISTORY_CMD, 0) == 0) == patched,
    "wrong driver");
  for (int cycle = 1; cycle <= cycles; ++cycle) {
    std::array<View,4> views;
    {
      auto context = std::make_shared<rclcpp::Context>();
      context->init(0, nullptr);
      {
        auto node = std::make_shared<rclcpp::Node>("soak", rclcpp::NodeOptions().context(context));
        if (cycle == 1) calibrate();
        std::vector<std::thread> workers;
        std::array<std::exception_ptr,4> errors{};
        for (int i = 0; i < 4; ++i) {
          workers.emplace_back([&,i] {
            try {
              lane(*node, i, cycle, views[i], stride);
            } catch (...) {
              errors[i] = std::current_exception();
            }
          });
        }
        for (auto & worker : workers) worker.join();
        for (auto & error : errors) {
          if (!error) continue;
          try {
            std::rethrow_exception(error);
          } catch (const std::exception & e) {
            std::cerr << "failed cycle=" << cycle << " " << e.what() << std::endl;
            return 3;
          }
        }
      }
      context->shutdown("cycle complete");
    }
    for (int i = 0; i < 4; ++i) {
      if (!stride) continue;
      require(views[i]->back() == static_cast<uint8_t>(cycle+i+31), "invalid after context");
      views[i].reset();
    }
    // Only inspect the pool after traffic is quiescent.
    std::this_thread::sleep_for(100ms);
    if (cycle % 10 == 0) {
      std::ifstream status("/proc/self/status");
      for (std::string line; std::getline(status,line);) {
        if (line.starts_with("VmRSS:") || line.starts_with("Threads:")) std::cout << line << std::endl;
      }
    }
    auto stats = snapshot("cycle", cycle);
    if (patched && stats.live) {
      std::this_thread::sleep_for(500ms);
      stats = snapshot("grace", cycle);
      require(!stats.live, "live allocations after grace");
    }
    require(stats.backed < 240 * MiB, "guest capacity guard");
  }
  std::cout << "completed=" << cycles << " samples=" << cycles * 128 << std::endl;
}
