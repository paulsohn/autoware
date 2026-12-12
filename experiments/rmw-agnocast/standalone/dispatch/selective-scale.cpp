// Persistent waiters share one reader. The publisher drains it only once
// all interested waits have returned. No interposition on the timed path.
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>

#include <algorithm>
#include <array>
#include <barrier>
#include <chrono>
#include <fstream>
#include <iostream>
#include <thread>
#include <vector>

namespace {
using namespace std::chrono_literals;
using Msg = std_msgs::msg::Int32;
using Clock = std::chrono::steady_clock;
constexpr int max_width = 16;

void check(bool ok, const char *message)
{
  if (!ok) throw std::runtime_error(message);
}

int64_t cpu(clockid_t id)
{
  timespec t{};
  check(clock_gettime(id, &t) == 0, "clock");
  return int64_t(t.tv_sec) * 1000000000 + t.tv_nsec;
}

struct Fixture
{
  rclcpp::Node::SharedPtr node = std::make_shared<rclcpp::Node>("wait_scale");
  rmw_context_t *ctx = rcl_context_get_rmw_context(
    node->get_node_base_interface()->get_context()->get_rcl_context().get());
  rclcpp::Publisher<Msg>::SharedPtr pub = node->create_publisher<Msg>("/active", 8);
  std::vector<rclcpp::Subscription<Msg>::SharedPtr> subscriptions;

  rmw_subscription_t *add(const std::string &name)
  {
    subscriptions.push_back(node->create_subscription<Msg>(name, 8, [](const Msg &) {}));
    return rcl_subscription_get_rmw_handle(subscriptions.back()->get_subscription_handle().get());
  }
  rmw_subscription_t *active = add("/active");
  std::array<void *, max_width> idle{};
  Fixture()
  {
    for (int i = 0; i < max_width; ++i) idle[i] = add("/idle_" + std::to_string(i))->data;
  }

  void take(int seq)
  {
    Msg msg;
    bool taken = false;
    check(rmw_take(active, &msg, &taken, nullptr) == RMW_RET_OK && taken && msg.data == seq,
          "lost or reordered");
    check(rmw_take(active, &msg, &taken, nullptr) == RMW_RET_OK && !taken, "duplicate");
  }

  void scale(int count, int width, int matches)
  {
    constexpr int warm = 8, frames = 96;
    std::barrier start(count + 1), returned(matches + 1);
    std::vector<Clock::time_point> times(matches);
    std::vector<rmw_guard_condition_t *> guards(count);
    std::vector<std::thread> threads;
    std::vector<clockid_t> clocks(count);
    std::vector<int64_t> before(count);
    for (int i = 0; i < count; ++i) {
      guards[i] = rmw_create_guard_condition(ctx);
      check(guards[i], "create guard");
      threads.emplace_back([&, i] {
        auto set = rmw_create_wait_set(ctx, width + 1);
        check(set, "create wait set");
        for (int seq = 0; seq < warm + frames; ++seq) {
          auto data = idle;
          // Width eight is a separate overlap control. Vary the other
          // readers even when every wait set includes the active reader.
          if (width == 8) {
            if (i >= max_width) std::reverse(data.begin(), data.end());
            std::rotate(data.begin(), data.begin() + i % max_width, data.end());
          }
          if (i < matches) data[width - 1] = active->data;
          rmw_subscriptions_t subs{size_t(width), data.data()};
          void *guard = guards[i]->data;
          rmw_guard_conditions_t list{1, &guard};
          if (!seq) start.arrive_and_wait();
          check(rmw_wait(&subs, &list, nullptr, nullptr, nullptr, set, nullptr) == RMW_RET_OK, "wait");
          auto now = Clock::now();
          if (i >= matches) {
            check(guard == guards[i]->data, "unrelated ready");
            break;
          }
          times[i] = now;
          check(!guard && data[width - 1] == active->data, "wrong readiness");
          for (int j = 0; j < width - 1; ++j) check(!data[j], "idle reader ready");
          returned.arrive_and_wait();
          // Do not re-enter until the publisher has consumed the sample.
          if (seq + 1 < warm + frames) returned.arrive_and_wait();
        }
        check(rmw_destroy_wait_set(set) == RMW_RET_OK, "destroy wait set");
      });
      check(!pthread_getcpuclockid(threads.back().native_handle(), &clocks[i]), "thread clock");
    }
    start.arrive_and_wait();
    std::vector<int64_t> first, last;
    first.reserve(frames);
    last.reserve(frames);
    int64_t process_start = 0;
    for (int seq = 0; seq < warm + frames; ++seq) {
      if (seq) returned.arrive_and_wait();
      std::this_thread::sleep_for(2ms);
      if (seq == warm) {
        for (int i = matches; i < count; ++i) before[i] = cpu(clocks[i]);
        process_start = cpu(CLOCK_PROCESS_CPUTIME_ID);
      }
      Msg msg;
      msg.data = seq;
      auto tx = Clock::now();
      pub->publish(msg);
      returned.arrive_and_wait();
      auto [lo, hi] = std::minmax_element(times.begin(), times.end());
      check(*lo >= tx, "premature readiness");
      if (seq >= warm) {
        first.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(*lo - tx).count());
        last.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(*hi - tx).count());
      }
      take(seq);
    }
    int64_t process = cpu(CLOCK_PROCESS_CPUTIME_ID) - process_start;
    int64_t idle_cpu = 0;
    for (int i = matches; i < count; ++i) idle_cpu += cpu(clocks[i]) - before[i];
    for (int i = matches; i < count; ++i)
      check(rmw_trigger_guard_condition(guards[i]) == RMW_RET_OK, "wake idle");
    for (auto &t : threads) t.join();
    for (auto g : guards) check(rmw_destroy_guard_condition(g) == RMW_RET_OK, "guard cleanup");
    std::sort(first.begin(), first.end());
    std::sort(last.begin(), last.end());
    std::cout << "scale," << count << ',' << width << ',' << matches << ','
              << (first[47]+first[48])/2 << ',' << first[91] << ','
              << (last[47]+last[48])/2 << ',' << last[91] << ',' << process << ',' << idle_cpu
              << std::endl;
  }
  void stress()
  {
    // /idle_0 is polled directly in this mode. Combine it with an ordinary
    // reader to exercise eventfd signaling alongside condition waits.
    constexpr int frames = 256;
    std::barrier ready(7), phase(3);
    std::vector<std::thread> workers, churn;
    for (int i = 0; i < 2; ++i) {
      workers.emplace_back([&, i] {
        auto set = rmw_create_wait_set(ctx, 2);
        check(set, "worker set");
        ready.arrive_and_wait();
        for (int seq = 0; seq <= frames; ++seq) {
          void *entries[] = {active->data, idle[i]};
          rmw_subscriptions_t subs{2, entries};
          check(rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, nullptr) == RMW_RET_OK,
                "mixed wait");
          check(!entries[1] && entries[0] == (seq == frames ? nullptr : active->data),
                "mixed readiness");
          if (seq == frames) break;
          phase.arrive_and_wait();
          phase.arrive_and_wait();
        }
        check(rmw_destroy_wait_set(set) == RMW_RET_OK, "worker cleanup");
      });
    }
    std::atomic<int> cycles{};
    for (int i = 0; i < 4; ++i) {
      churn.emplace_back([&, i] {
        ready.arrive_and_wait();
        for (int j = 0; j < 512; ++j) {
          auto set = rmw_create_wait_set(ctx, 2);
          check(set, "temporary set");
          void *entries[] = {idle[i % 2], idle[2]};
          rmw_subscriptions_t subs{2, entries};
          rmw_time_t timeout{0, j % 4 ? 300000u : 0u};
          auto start = Clock::now();
          auto rc = rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &timeout);
          check(rc == RMW_RET_TIMEOUT && !entries[0] && !entries[1], "wrong timeout mask");
          check(Clock::now() - start >= std::chrono::nanoseconds(timeout.nsec), "early timeout");
          // Destroy only after this thread's wait returns. Other threads
          // can still be publishing, sleeping or removing their own sets.
          check(rmw_destroy_wait_set(set) == RMW_RET_OK, "temporary cleanup");
          ++cycles;
        }
      });
    }
    ready.arrive_and_wait();
    int overlap = 0;
    for (int seq = 0; seq < frames; ++seq) {
      std::this_thread::sleep_for(500us);
      int done = cycles.load();
      if (done > 0 && done < 2048) ++overlap;
      Msg msg;
      msg.data = seq;
      pub->publish(msg);
      phase.arrive_and_wait();
      take(seq);
      phase.arrive_and_wait();
    }
    for (auto &t : churn) t.join();
    check(overlap > 0 && cycles == 2048, "no churn overlap");
    std::this_thread::sleep_for(2ms);
    rclcpp::shutdown();
    for (auto &t : workers) t.join();
    std::cout << "stress samples=" << frames << " matched=" << 2 * frames
              << " timeouts=" << cycles << " overlap=" << overlap << " shutdown=2" << std::endl;
  }
};
}

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  Fixture f;
  std::ifstream maps("/proc/self/maps");
  std::string line;
  bool found = false;
  while (std::getline(maps, line)) {
    if (line.find("/librmw_agnocast.so") == std::string::npos) continue;
    check(line.find(std::string("/pending/") + argv[1] + "/librmw_agnocast.so") != std::string::npos,
          "unexpected RMW library");
    found = true;
  }
  check(found, "missing RMW mapping");
  if (std::string(argv[2]) == "stress") {
    f.stress();
    return 0;
  }
  std::vector<std::array<int, 3>> cases;
  for (int width : {1, max_width}) {
    cases.push_back({1, width, 1});
    for (int n : {4, 16, 32})
      for (int m : {1, n/2, n}) cases.push_back({n, width, m});
  }
  if (argc > 3 && std::string(argv[3]) == "varied")
    for (int n : {16, 32})
      for (int m : {1, n/2, n}) cases.push_back({n, 8, m});
  if (std::string(argv[2]) == "reverse") std::reverse(cases.begin(), cases.end());
  for (auto [n, width, m] : cases) f.scale(n, width, m);
  rclcpp::shutdown();
}
