// White-box probe. Only run with the private library built from batch.patch.
#include "standalone.hpp"
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>

#include <chrono>
#include <fstream>
#include <iostream>
#include <thread>

namespace {
using namespace std::chrono_literals;
using Msg = std_msgs::msg::Int32;

void check(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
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
    check(line.find("/pending/batch/librmw_agnocast.so") != std::string::npos, "wrong RMW");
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
  rclcpp::shutdown();
  std::cout << "destroyed=16 delayed_notifications=12 unrelated=4" << std::endl;
}
