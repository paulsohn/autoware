#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>

#include <algorithm>
#include <atomic>
#include <fstream>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
using Msg = std_msgs::msg::Int32;
using Sub = rclcpp::Subscription<Msg>::SharedPtr;

void check(bool ok, const char * what)
{
  if (!ok) throw std::runtime_error(what);
}

auto handle(const Sub & sub)
{
  return rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get());
}

void measure(rclcpp::Node & node, rmw_context_t * ctx, size_t width)
{
  std::vector<Sub> readers;
  std::vector<void *> ids;
  for (size_t i = 0; i < width; ++i) {
    readers.push_back(node.create_subscription<Msg>(
      "bench_" + std::to_string(i), 4, [](const Msg &) {}));
    ids.push_back(handle(readers.back())->data);
  }
  auto pub = node.create_publisher<Msg>("bench_" + std::to_string(width - 1), 4);
  auto set = rmw_create_wait_set(ctx, width);
  check(set, "wait set");
  std::atomic<int> request{0};
  Clock::time_point sent;
  std::atomic<int> stamp{0};
  constexpr int warm = 100, count = 800;
  std::thread sender([&] {
    for (int i = 1; i <= warm + count; ++i) {
      while (request.load() != i) std::this_thread::sleep_for(20us);
      std::this_thread::sleep_for(500us);
      Msg m;
      m.data = i;
      sent = Clock::now();
      stamp.store(i);
      pub->publish(m);
    }
  });
  auto active = ids;
  std::vector<double> times;
  for (int i = 1; i <= warm + count; ++i) {
    active = ids;
    rmw_subscriptions_t subs{width, active.data()};
    rmw_time_t timeout{2, 0};
    request.store(i);
    auto rc = rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &timeout);
    auto returned = Clock::now();
    check(rc == RMW_RET_OK && stamp.load() == i && active.back() == ids.back(), "wake");
    check(std::count(active.begin(), active.end(), nullptr) == width - 1, "unrelated reader");
    bool taken{};
    Msg m;
    check(rmw_take(handle(readers.back()), &m, &taken, nullptr) == RMW_RET_OK &&
          taken && m.data == i, "take");
    if (i > warm) times.push_back(std::chrono::duration<double, std::micro>(returned - sent).count());
  }
  sender.join();
  check(rmw_destroy_wait_set(set) == RMW_RET_OK, "destroy");
  std::sort(times.begin(), times.end());
  std::cout << "width " << width << " count " << times.size() << " p50 " << times[count/2]
            << " p95 " << times[count*95/100-1] << std::endl;
}

// Keep the borrowed subscription handles alive through all in-flight waits.
void churn(rclcpp::Node & node, rmw_context_t * ctx)
{
  auto idle = node.create_subscription<Msg>("idle", 1, [](const Msg &) {});
  auto busy = node.create_subscription<Msg>("traffic", 1, [](const Msg &) {});
  auto pub = node.create_publisher<Msg>("traffic", 1);
  std::atomic<bool> done{false};
  std::atomic<int> started{0}, writes{0};
  std::thread sender([&] {
    while (!done) {
      pub->publish(Msg{});
      ++writes;
      std::this_thread::sleep_for(200us);
    }
  });
  std::vector<std::thread> threads;
  for (int i = 0; i < 8; ++i) {
    threads.emplace_back([&] {
      for (int j = 0; j <= 100; ++j) {
        auto set = rmw_create_wait_set(ctx, 1);
        check(set, "new wait set");
        void * reader = handle(idle)->data;
        rmw_subscriptions_t subs{1, &reader};
        rmw_time_t timeout{0, 1000000};
        if (j == 100) ++started;
        auto rc = rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set,
                           j == 100 ? nullptr : &timeout);
        check(!reader && rc == (j == 100 ? RMW_RET_OK : RMW_RET_TIMEOUT), "timeout or shutdown");
        check(rmw_destroy_wait_set(set) == RMW_RET_OK, "retire wait set");
      }
    });
  }
  for (int j = 0; j < 50; ++j) {
    auto sub = node.create_subscription<Msg>("traffic", 1, [](const Msg &) {});
    auto set = rmw_create_wait_set(ctx, 1);
    check(set, "churn wait set");
    void * reader = handle(sub)->data;
    rmw_subscriptions_t subs{1, &reader};
    rmw_time_t timeout{1, 0};
    check(rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &timeout) == RMW_RET_OK &&
          reader == handle(sub)->data, "churn wake");
    check(rmw_destroy_wait_set(set) == RMW_RET_OK, "churn retire");
  }
  while (started < 8) std::this_thread::sleep_for(1ms);
  std::this_thread::sleep_for(10ms);
  done = true;
  sender.join();
  rclcpp::shutdown();
  for (auto & t : threads) t.join();
  std::cout << "churn passed writes " << writes << std::endl;
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("wait_probe");
  std::ifstream maps("/proc/self/maps");
  std::string line;
  bool loaded = false;
  while (std::getline(maps, line))
    if (line.find(std::getenv("PATH_BENCH_EXPECT_RMW")) != std::string::npos) loaded = true;
  check(loaded, "unexpected plugin");
  auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
  auto ctx = rcl_context_get_rmw_context(context.get());
  measure(*node, ctx, 1);
  measure(*node, ctx, 128);
  churn(*node, ctx);
}
