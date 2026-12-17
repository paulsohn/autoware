#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <fcntl.h>
#include <sys/resource.h>

#include <fstream>
#include <iostream>
#include <thread>

using Msg = std_msgs::msg::UInt64;
using namespace std::chrono_literals;

void check(bool ok, const char * what)
{
  if (!ok) throw std::runtime_error(what);
}

int main(int argc, char ** argv)
{
  if (argc < 2) return 1;
  const std::string arm = argv[1];
  rclcpp::init(argc, argv);
  {
    auto node = std::make_shared<rclcpp::Node>("limit_test");
    auto reader = node->create_subscription<Msg>("/limit", 1, [](const Msg &) {});
    auto pub = node->create_publisher<Msg>("/limit", 1);
    auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
    auto ctx = rcl_context_get_rmw_context(context.get());
    auto raw = rcl_subscription_get_rmw_handle(reader->get_subscription_handle().get());
    std::ifstream maps("/proc/self/maps");
    std::string paths((std::istreambuf_iterator<char>(maps)), {});
    for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
      std::string prefix = lib.find("rmw_") == 0 ? arm : "candidate";
      check(paths.find("/work/" + prefix + "/install/" + lib) != paths.npos, lib.c_str());
    }
    maps.close();
    rlimit saved{};
    check(!getrlimit(RLIMIT_NOFILE, &saved), "get limit");
    for (int fd = 0; fd < 6; ++fd) check(fcntl(fd, F_GETFD) >= 0, "empty slot");
    const bool direct = std::getenv("AGNOCAST_RMW_POLL_TOPIC");
    if (argc == 3) {
      // Keep the limit low through the worker's next poll, independently
      // of the blocking wait optimization. This process has its own reader.
      std::this_thread::sleep_for(20ms);
      rlimit low{2, saved.rlim_max};
      check(!setrlimit(RLIMIT_NOFILE, &low), "lower limit");
      pub->publish(Msg{});
      std::this_thread::sleep_for(50ms);
      check(!setrlimit(RLIMIT_NOFILE, &saved), "restore limit");
      Msg value;
      bool taken = false;
      auto rc = rmw_take(raw, &value, &taken, nullptr);
      std::string why = rmw_get_error_string().str;
      rmw_reset_error();
      check(rc == RMW_RET_ERROR && !taken && why.find("poll IPC routes") != why.npos, why.c_str());
      std::cout << "CONFIRMED " << arm << " " << why << std::endl;
      rclcpp::shutdown();
      return 0;
    }
    unsigned errors = 0;
    for (int i = 0; i < 20; ++i) {
      auto guard = rmw_create_guard_condition(ctx);
      auto set = rmw_create_wait_set(ctx, 2);
      check(guard && set, "create");
      auto wait = [&](rlim_t limit, bool publish, bool idle, bool fail, bool forever = false) {
        void * slot = raw->data;
        void * trigger = guard->data;
        rmw_subscriptions_t subs{1, &slot};
        rmw_guard_conditions_t guards{1, &trigger};
        rmw_time_t timeout = idle ? rmw_time_t{0, 10000000} : rmw_time_t{1, 0};
        std::thread sender;
        if (!idle) sender = std::thread([&] {
          std::this_thread::sleep_for(10ms);
          if (publish) {
            Msg sample;
            sample.data = 42;
            pub->publish(sample);
          } else {
            check(rmw_trigger_guard_condition(guard) == RMW_RET_OK, "trigger");
          }
        });
        rlimit current{limit, saved.rlim_max};
        check(!setrlimit(RLIMIT_NOFILE, &current), "set limit");
        auto rc = rmw_wait(&subs, &guards, nullptr, nullptr, nullptr, set, forever ? nullptr : &timeout);
        check(!setrlimit(RLIMIT_NOFILE, &saved), "restore limit");
        if (sender.joinable()) sender.join();
        if (fail) {
          check(rc == RMW_RET_ERROR, "expected poll error");
          std::string why = rmw_get_error_string().str;
          rmw_reset_error();
          check(why.find("native ppoll failed") != why.npos, why.c_str());
          ++errors;
        } else if (idle) {
          check(rc == RMW_RET_TIMEOUT && !slot && !trigger, "timeout");
        } else if (publish) {
          Msg value;
          bool taken = false;
          check(rc == RMW_RET_OK && slot && !trigger, "reader readiness");
          check(rmw_take(raw, &value, &taken, nullptr) == RMW_RET_OK && taken &&
            value.data == 42, "sample");
        } else {
          check(rc == RMW_RET_OK && !slot && trigger, "guard readiness");
        }
      };
      if (!direct) wait(0, false, false, false);
      wait(saved.rlim_cur, false, false, false);
      const bool fail = direct || arm == "candidate";
      wait(0, false, false, fail);
      if (fail) {
        // The sender fired after ppoll returned. Consume that pending guard.
        void * slot = guard->data;
        rmw_guard_conditions_t guards{1, &slot};
        rmw_time_t immediate{};
        check(rmw_wait(nullptr, &guards, nullptr, nullptr, nullptr, set, &immediate) ==
          RMW_RET_OK && slot, "pending guard");
      }
      wait(6, false, false, false);
      wait(2, false, true, fail);
      if (!fail) {
        wait(6, true, false, false);
        wait(0, false, false, false, true);
      }
      wait(saved.rlim_cur, true, false, false);
      check(rmw_destroy_wait_set(set) == RMW_RET_OK, "wait set");
      check(rmw_destroy_guard_condition(guard) == RMW_RET_OK, "guard");
    }
    std::cout << "PASS " << arm << " direct=" << direct << " cycles=20 poll_errors=" << errors
              << std::endl;
  }
  rclcpp::shutdown();
}
