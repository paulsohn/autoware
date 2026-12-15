// Use the same private reader access as reader_failure_check. The predicate
// pauses an actual executor admission without instrumenting the RMW binary.
#include "endpoints.hpp"
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>
#include <atomic>
#include <fstream>
#include <future>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Msg = std_msgs::msg::Int32;

struct Record
{
  const std::thread::id executor = std::this_thread::get_id();
  mutable std::atomic<size_t> count{};
  mutable std::atomic<bool> on_executor{};
  static void report(const void *data, size_t n)
  {
    const auto &self = *static_cast<const Record *>(data);
    if (std::this_thread::get_id() == self.executor) self.on_executor = true;
    self.count += n;
  }
};

bool run(const rclcpp::Node::SharedPtr &node, bool old, const std::string &topic)
{
  Record rec;
  auto sub = node->create_subscription<Msg>(topic, 4, [](const Msg &) {});
  auto pub = node->create_publisher<Msg>(topic, 4);
  auto raw = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get());
  auto &reader = *static_cast<rmw_agnocast::endpoints::Reader *>(raw->data);
  auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
  auto set = rmw_create_wait_set(rcl_context_get_rmw_context(context.get()), 1);
  if (!set) return false;
  std::future<rmw_ret_t> registration;
  std::promise<void> registering;
  bool installed_early = false;
  {
    std::lock_guard lock(reader.context->mutex);
    reader.filter.matches = [&](const void *) {
      if (std::this_thread::get_id() != rec.executor || registration.valid()) return true;
      registration = std::async(std::launch::async, [&] {
        registering.set_value();
        return rmw_subscription_set_on_new_message_callback(raw, Record::report, &rec);
      });
      registering.get_future().wait();
      installed_early = registration.wait_for(50ms) == std::future_status::ready;
      return true;
    };
  }
  size_t sent = 0;
  bool ok = true;
  for (; sent < 200 && !registration.valid(); ++sent) {
    Msg m;
    m.data = sent;
    auto publisher = std::async(std::launch::async, [&] {
      std::this_thread::sleep_for(3ms);
      pub->publish(m);
    });
    void *slot = raw->data;
    rmw_subscriptions_t subs{1, &slot};
    rmw_time_t limit{1, 0};
    auto status = rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &limit);
    publisher.get();
    rclcpp::MessageInfo info;
    Msg result;
    if (status != RMW_RET_OK || !slot || !sub->take(result, info) || m.data != result.data) {
      ok = false;
      break;
    }
  }
  ok = registration.valid() && registration.get() == RMW_RET_OK && ok;
  if (ok) {
    ok = rec.count == sent && rec.on_executor == old && installed_early == old;
    std::cout << "attempts=" << sent << " reported=" << rec.count
              << " registration_completed_inside_admission=" << installed_early
              << " callback_on_executor=" << rec.on_executor << std::endl;
    // The next sample must reach the listener with no executor waiting.
    pub->publish(Msg{});
    const auto end = std::chrono::steady_clock::now() + 1s;
    while (rec.count == sent && std::chrono::steady_clock::now() < end)
      std::this_thread::sleep_for(1ms);
    ok = ok && rec.count == sent + 1;
  }
  if (rmw_subscription_set_on_new_message_callback(raw, nullptr, nullptr)) ok = false;
  {
    std::lock_guard lock(reader.context->mutex);
    reader.filter.matches = {};
  }
  return rmw_destroy_wait_set(set) == RMW_RET_OK && ok;
}

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("registration_probe");
  std::ifstream maps("/proc/self/maps");
  std::string loaded((std::istreambuf_iterator<char>(maps)), std::istreambuf_iterator<char>());
  if (loaded.find(std::getenv("PATH_BENCH_EXPECT_RMW")) == std::string::npos) return 2;
  for (int i = 0; i < 10; ++i)
    if (!run(node, argc > 1, "/registration_" + std::to_string(i))) return 3;
  rclcpp::shutdown();
}
