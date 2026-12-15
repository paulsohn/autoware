// Exercise a blocked notification callback, plus an executor paused inside rmw_wait.
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>
#include <atomic>
#include <chrono>
#include <dlfcn.h>
#include <future>
#include <fstream>
#include <iostream>
#include <poll.h>
#include <thread>

using namespace std::chrono_literals;
using Msg = std_msgs::msg::Int32;
static thread_local bool pause_poll;
static std::atomic<bool> entered, release_poll;

extern "C" int ppoll(pollfd *fds, nfds_t count, const timespec *timeout, const sigset_t *mask)
{
  static auto next = reinterpret_cast<decltype(&ppoll)>(dlsym(RTLD_NEXT, "ppoll"));
  if (pause_poll) {
    entered = true;
    while (!release_poll) std::this_thread::sleep_for(1ms);
    pause_poll = false;
  }
  return next(fds, count, timeout, mask);
}

struct Gate {
  mutable std::atomic<bool> started{};
  std::atomic<bool> done{};
  static void hold(const void *ptr, size_t) {
    const auto &gate = *static_cast<const Gate *>(ptr);
    gate.started = true;
    while (!gate.done) std::this_thread::sleep_for(1ms);
  }
};

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("hold_probe");
  auto ctx = rcl_context_get_rmw_context(node->get_node_base_interface()->get_context()->get_rcl_context().get());
  auto sub = node->create_subscription<Msg>("probe", 32, [](const Msg &){});
  auto pub = node->create_publisher<Msg>("probe", 1);
  auto handle = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get());
  std::ifstream maps("/proc/self/maps");
  std::string loaded((std::istreambuf_iterator<char>(maps)), std::istreambuf_iterator<char>());
  if (loaded.find(std::getenv("PATH_BENCH_EXPECT_RMW")) == std::string::npos) return 12;
  auto guard = rmw_create_guard_condition(ctx);
  auto set = rmw_create_wait_set(ctx, 2);
  if (!handle || !guard || !set) return 1;
  auto wait = [&](bool pause) {
    pause_poll = pause;
    void *slot = handle->data, *g = guard->data;
    rmw_subscriptions_t subs{1, &slot};
    rmw_guard_conditions_t guards{1, &g};
    rmw_time_t limit{2,0};
    auto ret = rmw_wait(&subs, &guards, nullptr, nullptr, nullptr, set, &limit);
    return ret == RMW_RET_OK ? int(slot != nullptr) + 2*int(g != nullptr) : -1;
  };
  auto take = [&] {
    Msg value;
    rclcpp::MessageInfo info;
    return sub->take(value,info) ? value.data : -1;
  };
  if (argc > 1) {
    auto future = std::async(std::launch::async, wait, true);
    while (!entered) std::this_thread::sleep_for(1ms);
    for (int i=0; i<16; ++i) {
      Msg m;
      m.data = i;
      pub->publish(m);
      std::this_thread::sleep_for(5ms);
    }
    std::this_thread::sleep_for(50ms);
    pub.reset();
    release_poll = true;
    if (future.get()!=1) return 2;
    for (int i=0; i<16; ++i) if (take()!=i) return 3;
    if (take()!=-1) return 4;
    std::cout << "held wait, retired depth-1 publisher, 16/16" << std::endl;
  } else {
    Gate gate;
    if (rmw_subscription_set_on_new_message_callback(handle, Gate::hold, &gate)) return 5;
    pub->publish(Msg{});
    while (!gate.started) std::this_thread::sleep_for(1ms);
    if (take()!=0) return 6;
    auto future = std::async(std::launch::async, wait, false);
    std::this_thread::sleep_for(50ms);
    if (rmw_trigger_guard_condition(guard)) return 7;
    bool timely = future.wait_for(300ms)==std::future_status::ready;
    gate.done = true;
    if (future.get()!=2) return 8;
    if (rmw_subscription_set_on_new_message_callback(handle, nullptr, nullptr)) return 9;
    std::cout << "guard while notification is held: " << (timely?"ready":"blocked") << std::endl;
    if (!timely) return 10;
  }
  if (rmw_destroy_wait_set(set) || rmw_destroy_guard_condition(guard)) return 11;
  rclcpp::shutdown();
}
