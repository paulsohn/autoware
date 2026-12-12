// Two wait sets watch one reader. A third waits on another topic in the
// same context. Count actual condition-variable returns before filtering.
#include <dlfcn.h>
#include <pthread.h>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>

#include <atomic>
#include <chrono>
#include <iostream>
#include <thread>

namespace {
using Msg = std_msgs::msg::Int32;
using namespace std::chrono_literals;
thread_local int worker = -1;
std::atomic<int> entered[3]{}, resumed[3]{};

void require(bool ok, const char * message)
{
  if (!ok) throw std::runtime_error(message);
}
}

extern "C" int pthread_cond_wait(pthread_cond_t *cv, pthread_mutex_t *mutex)
{
  static auto next = reinterpret_cast<decltype(&pthread_cond_wait)>(
    dlsym(RTLD_NEXT, "pthread_cond_wait"));
  if (worker >= 0) ++entered[worker];
  int rc = next(cv, mutex);
  if (worker >= 0 && rc == 0) ++resumed[worker];
  return rc;
}

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("selective_waiters");
  auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
  auto ctx = rcl_context_get_rmw_context(context.get());
  auto pub = node->create_publisher<Msg>("/active", 8);
  auto active = node->create_subscription<Msg>("/active", 8, [](const Msg &) {});
  auto idle = node->create_subscription<Msg>("/idle", 8, [](const Msg &) {});
  auto raw = rcl_subscription_get_rmw_handle(active->get_subscription_handle().get());
  auto other = rcl_subscription_get_rmw_handle(idle->get_subscription_handle().get());
  rmw_wait_set_t *sets[3];
  for (auto &set : sets) {
    set = rmw_create_wait_set(ctx, 1);
    require(set, "wait set allocation failed");
  }
  auto wait = [&](int i, bool stop) {
    auto expected = i == 2 ? other->data : raw->data;
    void *data = expected;
    rmw_subscriptions_t list{1, &data};
    worker = i;
    auto result = rmw_wait(&list, nullptr, nullptr, nullptr, nullptr, sets[i], nullptr);
    worker = -1;
    require(result == RMW_RET_OK && data == (stop ? nullptr : expected), "wrong readiness");
  };
  std::thread unrelated(wait, 2, true);
  constexpr int frames = 64;
  for (int seq = 0; seq <= frames; ++seq) {
    int first = entered[0], second = entered[1];
    std::thread a(wait, 0, seq == frames), b(wait, 1, seq == frames);
    auto limit = std::chrono::steady_clock::now() + 2s;
    while (entered[0] == first || entered[1] == second || !entered[2]) {
      require(std::chrono::steady_clock::now() < limit, "condition wait not observed");
      std::this_thread::sleep_for(100us);
    }
    if (seq == frames) {
      rclcpp::shutdown();
    } else {
      Msg msg;
      msg.data = seq;
      pub->publish(msg);
    }
    a.join();
    b.join();
    if (seq == frames) break;
    Msg msg;
    bool taken = false;
    require(rmw_take(raw, &msg, &taken, nullptr) == RMW_RET_OK && taken && msg.data == seq,
            "missing or reordered sample");
    require(rmw_take(raw, &msg, &taken, nullptr) == RMW_RET_OK && !taken, "duplicate");
  }
  unrelated.join();
  std::cout << "samples=" << frames << " matched_waits=" << frames * 2
            << " shutdown=3 idle_returns_including_shutdown=" << resumed[2] << std::endl;
  for (auto set : sets) require(rmw_destroy_wait_set(set) == RMW_RET_OK, "destroy failed");
}
