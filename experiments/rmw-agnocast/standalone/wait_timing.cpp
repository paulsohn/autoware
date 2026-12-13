#include <rclcpp/rclcpp.hpp>

#include <std_msgs/msg/int32.hpp>

#include <algorithm>
#include <atomic>
#include <cstdlib>
#include <ctime>
#include <iostream>
#include <thread>

using Msg = std_msgs::msg::Int32;
using Clock = std::chrono::steady_clock;

/// Measure empty polls and a one-at-a-time handoff on a mixed guard and subscription wait set.
int main(int argc, char ** argv)
{
  const auto * topic = std::getenv("AGNOCAST_RMW_POLL_TOPIC");
  if (!topic || std::string_view(topic) != "/wait_input") {
    std::cerr << "Set AGNOCAST_RMW_POLL_TOPIC=/wait_input for the direct reader" << std::endl;
    return 2;
  }
  rclcpp::init(argc, argv);
  auto node = rclcpp::Node::make_shared("wait_timing");
  auto input = node->create_subscription<Msg>("/wait_input", 10, [](const Msg &) {});
  auto output = node->create_publisher<Msg>("/wait_input", 10);
  auto ctx = rcl_context_get_rmw_context(
    node->get_node_base_interface()->get_context()->get_rcl_context().get());
  auto raw = rcl_subscription_get_rmw_handle(input->get_subscription_handle().get());
  auto guard = rmw_create_guard_condition(ctx);
  auto set = rmw_create_wait_set(ctx, 2);
  if (!guard || !set) return 3;
  auto wait = [&](bool instant) {
    void * reader = raw->data;
    void * trigger = guard->data;
    rmw_subscriptions_t subs{1, &reader};
    rmw_guard_conditions_t guards{1, &trigger};
    rmw_time_t timeout{instant ? 0u : 2u, 0};
    auto ret = rmw_wait(&subs, &guards, nullptr, nullptr, nullptr, set, &timeout);
    if (instant ? ret != RMW_RET_TIMEOUT : (ret != RMW_RET_OK || !reader || trigger)) std::abort();
  };
  std::vector<double> times;
  for (int i = 0; i < 200; ++i) wait(true);
  auto begin = Clock::now();
  for (int i = 0; i < 20000; ++i) wait(true);
  double empty = std::chrono::duration<double, std::nano>(Clock::now() - begin).count() / 20000;
  std::atomic<int> ack{-1};
  std::thread sender([&] {
    for (int i = 0; i < 5200; ++i) {
      // Publish the first sample immediately, then wait for each preceding take.
      ack.wait(i - 2);
      Msg m;
      m.data = i;
      output->publish(m);
    }
  });
  auto cpu = std::clock();
  for (int i = 0; i < 5200; ++i) {
    auto start = Clock::now();
    wait(false);
    Msg m;
    bool taken = false;
    if (rmw_take(raw, &m, &taken, nullptr) != RMW_RET_OK || !taken || m.data != i) std::abort();
    if (i >= 200)
      times.push_back(std::chrono::duration<double, std::micro>(Clock::now() - start).count());
    ack.store(i);
    ack.notify_one();
  }
  sender.join();
  double cpu_us = 1e6 * (std::clock() - cpu) / CLOCKS_PER_SEC / 5200;
  std::sort(times.begin(), times.end());
  std::cout << "empty_ns=" << empty << " median_us=" << times[2500] << " p95_us=" << times[4750]
            << " cpu_us=" << cpu_us << std::endl;
  if (rmw_destroy_wait_set(set) != RMW_RET_OK || rmw_destroy_guard_condition(guard) != RMW_RET_OK)
    return 1;
  rclcpp::shutdown();
}
