#include "endpoints.hpp"
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>

using namespace std::chrono_literals;
using Msg = std_msgs::msg::UInt64;
using Sub = rclcpp::Subscription<Msg>;

void check(bool ok, const char * why)
{
  if (!ok) throw std::runtime_error(why);
}
template<class F> void until(F done, const char * why)
{
  auto end = std::chrono::steady_clock::now() + 2s;
  while (!done()) {
    check(std::chrono::steady_clock::now() < end, why);
    std::this_thread::sleep_for(1ms);
  }
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 2;
  // Record the specific uncaught self-join failure without producing a core file.
  std::set_terminate([] {
    if (auto pending = std::current_exception()) {
      try {
        std::rethrow_exception(pending);
      } catch (const std::system_error & e) {
        std::cerr << e.what() << std::endl;
        if (e.code() == std::errc::resource_deadlock_would_occur) std::_Exit(86);
      } catch (const std::exception & e) {
        std::cerr << e.what() << std::endl;
      } catch (...) {}
    }
    std::_Exit(87);
  });
  rclcpp::init(argc, argv);
  std::string prefix = argv[1], mode = argv[2];
  auto node = std::make_shared<rclcpp::Node>("callback_lifetime");
  auto pub = node->create_publisher<Msg>("retire", 8);
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
      "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
    auto path = "/work/" + (lib.find("rmw_") == 0 ? prefix : "candidate") + "/install/" + lib;
    check(paths.find(path) != paths.npos, path.c_str());
  }
  maps.close();
  const bool direct = std::getenv("AGNOCAST_RMW_POLL_TOPIC");
  const bool retain = mode == "retain";
  auto count = [](const char * dir) {
    using Iter = std::filesystem::directory_iterator;
    return std::distance(Iter(dir), Iter{});
  };
  pub->get_subscription_count();
  const auto threads = count("/proc/self/task");
  const auto fds = count("/proc/self/fd");
  size_t admitted = 0;
  for (int i = 0; i < 20; ++i) {
    Sub::SharedPtr sub;
    Msg::ConstSharedPtr held;
    const Msg * address = nullptr;
    std::atomic<unsigned> calls{};
    sub = node->create_subscription<Msg>("retire", 8, [&](Msg::ConstSharedPtr m) {
      check(m->data == 42 && m.get() == address, "incorrect loan");
      if (retain) held = m;
      sub.reset();
      ++calls;
    });
    std::weak_ptr<Sub> weak = sub;
    std::weak_ptr<rcl_subscription_t> handle = sub->get_subscription_handle();
    auto send = [&] {
      auto loan = pub->borrow_loaned_message();
      address = &loan.get();
      loan.get().data = 42;
      pub->publish(std::move(loan));
    };
    if (mode == "single" || mode == "events" || mode == "multi" || retain) {
      std::unique_ptr<rclcpp::Executor> exec;
      if (mode == "events")
        exec = std::make_unique<rclcpp::executors::EventsCBGExecutor>(rclcpp::ExecutorOptions{}, 2);
      else if (mode == "multi")
        exec = std::make_unique<rclcpp::executors::MultiThreadedExecutor>(rclcpp::ExecutorOptions{}, 2);
      else exec = std::make_unique<rclcpp::executors::SingleThreadedExecutor>();
      exec->add_node(node);
      if (mode == "multi" || mode == "events") {
        std::thread spin([&] { exec->spin(); });
        // Publishing is safe before spin starts. The callback itself is the barrier.
        send();
        until([&] { return calls == 1; }, "dispatch");
        exec->cancel();
        spin.join();
      } else {
        send();
        until([&] { exec->spin_once(5ms); return calls == 1; }, "dispatch");
      }
      exec->remove_node(node);
      exec.reset();
      check(weak.expired(), "wrapper retained");
      if (retain) {
        auto h = handle.lock();
        check(bool(h) && pub->get_subscription_count() == 1, "missing loan owner");
        auto & r = *static_cast<rmw_agnocast::endpoints::Reader *>(
          rcl_subscription_get_rmw_handle(h.get())->data);
        for (int batch = 0; batch < 32; ++batch) {
          for (int j = 0; j < 8; ++j) pub->publish(Msg{});
          if (!direct) until([&] {
            std::lock_guard lock(r.context->mutex);
            return r.sequence == 1u + 8u * (batch + 1);
          }, "retained reader backlog");
        }
        {
          std::lock_guard lock(r.context->mutex);
          check(r.pending.size() == (direct ? 0u : 8u), "history depth");
          admitted += r.sequence - 1;
        }
        check(held->data == 42 && calls == 1, "retained sample");
        h.reset();
        held.reset();
      }
    } else {
      std::promise<void> entered, resume, finished, first, next;
      auto second = next.get_future().share();
      auto go = resume.get_future().share();
      auto notify = [&] {
        auto owner = weak.lock();
        check(bool(owner), "notification owner");
        ++calls;
        if (mode == "batch" && calls == 1) {
          first.set_value();
          second.wait();
          return;
        }
        entered.set_value();
        go.wait();
        owner.reset();
        finished.set_value();
      };
      if (mode == "raw") {
        auto callback = [](const void * data, size_t) { (*static_cast<const decltype(notify) *>(data))(); };
        check(rcl_subscription_set_on_new_message_callback(sub->get_subscription_handle().get(),
          callback, &notify) == RCL_RET_OK, "raw registration");
      } else {
        sub->set_on_new_message_callback([&](size_t) { notify(); });
      }
      send();
      if (mode == "batch") {
        check(first.get_future().wait_for(2s) == std::future_status::ready, "first callback");
        for (int j = 0; j < 8; ++j) pub->publish(Msg{});
        next.set_value();
      }
      check(entered.get_future().wait_for(2s) == std::future_status::ready, "notification start");
      if (mode == "last" || mode == "raw" || mode == "batch" || mode == "pin") {
        auto pin = mode == "pin" ? handle.lock() : nullptr;
        sub.reset();
        resume.set_value();
        check(finished.get_future().wait_for(2s) == std::future_status::ready, "notification end");
        pin.reset();
      } else {
        rclcpp::executors::SingleThreadedExecutor exec;
        exec.add_node(node);
        std::promise<void> clearing;
        auto clear = std::async(std::launch::async, [&] {
          clearing.set_value();
          sub->clear_on_new_message_callback();
        });
        clearing.get_future().wait();
        exec.remove_node(node);
        check(clear.wait_for(2ms) == std::future_status::timeout, "clear returned during callback");
        if (mode == "shutdown") rclcpp::shutdown();
        resume.set_value();
        clear.get();
        if (mode != "shutdown") pub->publish(Msg{});
        sub.reset();
      }
    }
    check(calls == (mode == "batch" ? 2u : 1u) && weak.expired() && handle.expired(), "destruction");
    if (mode == "shutdown") break;
    until([&] { return pub->get_subscription_count() == 0; }, "stale match");
  }
  if (mode == "raw" || mode == "last" || mode == "batch" || mode == "pin") {
    until([&] { return count("/proc/self/task") == threads + (prefix == "retire-join") && count("/proc/self/fd") == fds; },
      "worker or descriptor remained");
  }
  std::cout << "PASS " << prefix << " " << mode << " direct=" << direct
            << " iterations=" << (mode == "shutdown" ? 1 : 20) << " admitted=" << admitted << std::endl;
  if (rclcpp::ok()) rclcpp::shutdown();
}
