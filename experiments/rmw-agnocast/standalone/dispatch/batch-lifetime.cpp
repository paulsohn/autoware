// White-box probe. Only run with the matching private library.
#include "standalone.hpp"
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>

#include <atomic>
#include <chrono>
#include <fstream>
#include <iostream>
#include <random>
#include <thread>
#include <vector>

namespace {
using namespace std::chrono_literals;
using Msg = std_msgs::msg::Int32;

void check(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
}

// Two publishers continue while a guard is triggered and readers join
// and leave. Every subscription outlives its own wait and take.
void live_churn(const rclcpp::Node::SharedPtr & node, rmw_context_t * ctx)
{
  auto guard = rmw_create_guard_condition(ctx);
  check(guard, "live guard");
  auto set = rmw_create_wait_set(ctx, 2);
  check(set, "live wait set");
  std::atomic<bool> stop{};
  std::vector<std::thread> writers;
  for (int i = 0; i < 2; ++i) {
    auto pub = node->create_publisher<Msg>("/live_" + std::to_string(i), 8);
    writers.emplace_back([&, pub, i] {
      Msg msg;
      msg.data = i;
      while (!stop) {
        pub->publish(msg);
        msg.data += 2;
        std::this_thread::sleep_for(1ms);
      }
    });
  }
  std::thread trigger([&] {
    while (!stop) {
      check(rmw_trigger_guard_condition(guard) == RMW_RET_OK, "trigger");
      std::this_thread::sleep_for(2ms);
    }
  });
  int signals = 0;
  std::mt19937 rng(193);
  for (int i = 0; i < 64; ++i) {
    int topic = i % 2;
    auto sub = node->create_subscription<Msg>("/live_" + std::to_string(topic), 8, [](const Msg &) {});
    auto raw = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get());
    int last = -1;
    auto until = std::chrono::steady_clock::now() + 1s;
    for (int n = 0; n < 4;) {
      check(std::chrono::steady_clock::now() < until, "stalled live reader");
      void * entry = raw->data;
      void * signal = guard->data;
      rmw_subscriptions_t subs{1, &entry};
      rmw_guard_conditions_t guards{1, &signal};
      rmw_time_t timeout{0, (rng() % 5) * 500000};
      auto rc = rmw_wait(&subs, &guards, nullptr, nullptr, nullptr, set, &timeout);
      check(rc == (entry || signal ? RMW_RET_OK : RMW_RET_TIMEOUT), "invalid mask");
      if (signal) ++signals;
      if (!entry) continue;
      Msg msg;
      bool taken = false;
      check(rmw_take(raw, &msg, &taken, nullptr) == RMW_RET_OK && taken, "live take");
      check(msg.data % 2 == topic && msg.data > last, "wrong topic or order");
      last = msg.data;
      ++n;
    }
  }
  stop = true;
  for (auto & writer : writers) writer.join();
  trigger.join();
  check(signals && rmw_destroy_wait_set(set) == RMW_RET_OK, "live cleanup");
  check(rmw_destroy_guard_condition(guard) == RMW_RET_OK, "guard cleanup");
  std::cout << "subscriptions=64 takes=256 guard_returns=" << signals << std::endl;
}
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("batch_lifetime");
  auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
  auto ctx = rcl_context_get_rmw_context(context.get());
  std::ifstream maps("/proc/self/maps");
  std::string line;
  bool found = false;
  while (std::getline(maps, line)) {
    if (line.find("/librmw_agnocast.so") == std::string::npos) continue;
    check(line.find("/pending/" PROBE_ARM "/librmw_agnocast.so") != std::string::npos, "wrong RMW");
    found = true;
  }
  check(found, "missing RMW");
  auto & state = *reinterpret_cast<standalone::Context *>(ctx->impl);
  std::vector<rclcpp::Subscription<Msg>::SharedPtr> readers;
  std::vector<void *> data;
  for (int i = 0; i < 5; ++i) {
    readers.push_back(node->create_subscription<Msg>(
      "/batch_" + std::to_string(i), 1, [](const Msg &) {}));
    data.push_back(rcl_subscription_get_rmw_handle(readers.back()->get_subscription_handle().get())->data);
  }

  // Reuse the notifying thread across batches. Each wait has a distinct
  // list. Three watch reader zero and one is unrelated.
  for (int round = 0; round < 4; ++round) {
    std::vector<std::thread> workers;
    for (int i = 1; i <= 4; ++i) {
      workers.emplace_back([&, i] {
        auto set = rmw_create_wait_set(ctx, 2);
        check(set, "wait set");
        void * entries[] = {data[i], data[i == 4 ? 1 : 0]};
        rmw_subscriptions_t subs{2, entries};
        rmw_time_t timeout{0, 200000000};
        check(rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &timeout) == RMW_RET_TIMEOUT,
              "timeout");
        check(rmw_destroy_wait_set(set) == RMW_RET_OK, "teardown");
      });
    }
    std::vector<std::weak_ptr<std::condition_variable>> selected;
    std::weak_ptr<std::condition_variable> unrelated;
    {
      standalone::WakeBatch batch;
      auto limit = std::chrono::steady_clock::now() + 1s;
      for (;;) {
        std::unique_lock lock(state.mutex);
        int count = 0;
        for (auto w = state.blocked; w; w = w->next) ++count;
        if (count == 4) {
          for (auto w = state.blocked; w; w = w->next) {
            if (w->watches(data[0])) selected.push_back(w->changed);
            else unrelated = w->changed;
          }
          state.collect_locked(batch, data[0]);
          break;
        }
        lock.unlock();
        check(std::chrono::steady_clock::now() < limit, "missing registrations");
        std::this_thread::sleep_for(1ms);
      }
      // Force every owner to disappear before the first notification.
      for (auto & worker : workers) worker.join();
      check(selected.size() == 3 && unrelated.expired(), "incorrect selection");
      for (auto & signal : selected) check(!signal.expired(), "premature destruction");
      batch.signal();
    }
    for (auto & signal : selected) check(signal.expired(), "retained after batch");
  }
  live_churn(node, ctx);
  rclcpp::shutdown();
  std::cout << "destroyed=16 delayed_notifications=12 unrelated=4" << std::endl;
}
