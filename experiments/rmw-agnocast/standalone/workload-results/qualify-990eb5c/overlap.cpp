// Two independent single-subscription waits race with the worker on one reader.
// A third wait watches the same reader through the ordinary multi-slot path.
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>
#include <atomic>
#include <chrono>
#include <fstream>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Msg = std_msgs::msg::Int32;

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("overlap_probe");
  std::ifstream maps("/proc/self/maps");
  std::string loaded((std::istreambuf_iterator<char>(maps)), std::istreambuf_iterator<char>());
  if (loaded.find(std::getenv("PATH_BENCH_EXPECT_RMW")) == std::string::npos) return 1;
  auto ctx = rcl_context_get_rmw_context(node->get_node_base_interface()->get_context()->get_rcl_context().get());
  auto sub = node->create_subscription<Msg>("shared", 1, [](const Msg &){});
  auto idle = node->create_subscription<Msg>("idle", 1, [](const Msg &){});
  auto pub = node->create_publisher<Msg>("shared", 1);
  auto a = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get())->data;
  auto b = rcl_subscription_get_rmw_handle(idle->get_subscription_handle().get())->data;
  auto guard = rmw_create_guard_condition(ctx);
  if (!guard) return 2;
  for (int i = 0; i < 100; ++i) {
    std::atomic<int> started{}, ready{}, unblocked{};
    auto wait = [&](int mode) {
      auto set = rmw_create_wait_set(ctx, 2);
      if (!set) std::abort();
      void *slots[] = {mode == 0 ? b : a, b};
      rmw_subscriptions_t subs{mode == 2 ? 2u : 1u, slots};
      void *token = guard->data;
      rmw_guard_conditions_t guards{1, &token};
      rmw_time_t limit{2,0};
      ++started;
      auto ret = rmw_wait(&subs, mode == 0 ? &guards : nullptr, nullptr, nullptr, nullptr, set, &limit);
      if (ret == RMW_RET_OK && rmw_destroy_wait_set(set) == RMW_RET_OK) {
        if (mode == 0 && !slots[0] && token) ++unblocked;
        if (mode && slots[0] == a && (mode == 1 || !slots[1])) ++ready;
      }
    };
    std::thread one(wait,1), two(wait,1), multi(wait,2), unrelated(wait,0);
    while (started < 4) std::this_thread::sleep_for(100us);
    std::this_thread::sleep_for(5ms);
    Msg msg;
    msg.data = i;
    pub->publish(msg);
    one.join();
    two.join();
    multi.join();
    if (rmw_trigger_guard_condition(guard) != RMW_RET_OK) std::abort();
    unrelated.join();
    if (ready != 3 || unblocked != 1) return 3;
    Msg taken;
    rclcpp::MessageInfo info;
    if (!sub->take(taken, info) || taken.data != i || sub->take(taken, info)) return 4;
  }
  if (rmw_destroy_guard_condition(guard)) return 5;
  std::cout << "100 rounds: two single waits, one multi wait, unrelated guard, exact take passed\n";
  rclcpp::shutdown();
}
