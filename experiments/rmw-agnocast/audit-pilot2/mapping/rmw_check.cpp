#include <fcntl.h>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <sys/resource.h>
#include <fstream>
#include <iostream>
#include <thread>

using Message = std_msgs::msg::UInt64;
using namespace std::chrono_literals;

void require(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
}

std::string take(rclcpp::Subscription<Message> & sub, unsigned expected)
{
  Message msg;
  auto * handle = rcl_subscription_get_rmw_handle(sub.get_subscription_handle().get());
  auto deadline = std::chrono::steady_clock::now() + 3s;
  for (;;) {
    bool taken = false;
    auto result = rmw_take(handle, &msg, &taken, nullptr);
    if (result != RMW_RET_OK) {
      auto error = std::string(rmw_get_error_string().str);
      rmw_reset_error();
      require(result == RMW_RET_ERROR && !taken &&
        (error.find("publisher pool") != std::string::npos ||
         error.find("incomplete mapping") != std::string::npos), error.c_str());
      return "error";
    }
    if (taken) {
      require(msg.data == expected, "incorrect sample");
      return "ok";
    }
    require(std::chrono::steady_clock::now() < deadline, "no data");
    std::this_thread::sleep_for(1ms);
  }
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 2;
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node("map_test", rclcpp::NodeOptions().enable_rosout(false));
    std::ifstream maps("/proc/self/maps");
    std::string paths((std::istreambuf_iterator<char>(maps)), {});
    const char * arm = std::getenv("WAIT_ARM");
    for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so"}) {
      std::string prefix = arm && lib.find("rmw_") == 0 ? arm : "candidate";
      require(paths.find("/work/" + prefix + "/install/" + lib) != paths.npos, lib.c_str());
    }
    require(paths.find(argv[1]) != paths.npos, "wrong transport");
    maps.close();
    int i;
    if (std::string(argv[2]) != "reader") {
      auto pub = node.create_publisher<Message>(argv[2], 4);
      std::cout << "ready" << std::endl;
      while (std::cin >> i && i) {
        Message msg;
        msg.data = i;
        pub->publish(msg);
        std::cout << "sent" << std::endl;
      }
    } else {
      auto noop = [](const Message &) {};
      auto a = node.create_subscription<Message>("/map_a", 4, noop);
      auto b = node.create_subscription<Message>("/map_b", 4, noop);
      auto other = node.create_subscription<Message>("/map_b", 4, noop);
      auto context = node.get_node_base_interface()->get_context()->get_rcl_context();
      auto set = arm ? rmw_create_wait_set(rcl_context_get_rmw_context(context.get()), 2) : nullptr;
      auto raw = rcl_subscription_get_rmw_handle(b->get_subscription_handle().get());
      const bool mixed = std::getenv("WAIT_MIXED");
      auto healthy = rcl_subscription_get_rmw_handle(a->get_subscription_handle().get());
      auto wait = [&](unsigned seconds, bool both = false) {
        void * slots[] = {raw->data, healthy->data};
        rmw_subscriptions_t subs{both ? 2u : 1u, slots};
        rmw_time_t limit{seconds, 0};
        auto rc = rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &limit);
        if (rc == RMW_RET_OK) require(slots[0] && (!both || slots[1]), "wrong ready state");
        if (rc == RMW_RET_ERROR) {
          std::string why = rmw_get_error_string().str;
          rmw_reset_error();
          require(why.find("publisher pool") != why.npos, why.c_str());
        }
        return rc;
      };
      if (arm) require(set && wait(0) == RMW_RET_TIMEOUT, "warm wait");
      rlimit saved{};
      require(!getrlimit(RLIMIT_NOFILE, &saved), "getrlimit");
      std::cout << "ready" << std::endl;
      while (std::cin >> i && i) {
        if (i == -1) {
          if (mixed) {
            void * slot = healthy->data;
            rmw_subscriptions_t subs{1, &slot};
            rmw_time_t limit{2, 0};
            require(rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &limit) ==
              RMW_RET_OK && slot, "healthy reader not ready");
          }
          // Leave room for ppoll to inspect the routes. All lower slots must be occupied.
          if (arm) {
            for (int fd = 0; fd < 6; ++fd) require(fcntl(fd, F_GETFD) >= 0, "open slot");
          }
          rlimit limit{arm ? 6u : 0u, saved.rlim_max};
          require(!setrlimit(RLIMIT_NOFILE, &limit), "limit reader");
          std::cout << "armed" << std::endl;
          continue;
        }
        auto sub = i == 1 || i == 4 ? a : (i == 3 ? other : b);
        if (arm && i == 2) {
          const bool direct = std::getenv("AGNOCAST_RMW_POLL_TOPIC");
          const bool early = direct && std::string(arm) != "candidate";
          const bool lost = early && std::string(arm) == "wait-original";
          require(wait(2, mixed) == (early ? RMW_RET_ERROR : RMW_RET_OK), "initial wait");
          require(!setrlimit(RLIMIT_NOFILE, &saved), "restore limit");
          require(wait(0) == (lost ? RMW_RET_TIMEOUT : RMW_RET_OK), "second wait");
          bool taken = true;
          Message value;
          auto rc = rmw_take(raw, &value, &taken, nullptr);
          require(!taken && rc == (lost ? RMW_RET_OK : RMW_RET_ERROR), "take after wait");
          if (!lost) {
            std::string why = rmw_get_error_string().str;
            rmw_reset_error();
            require(why.find("publisher pool") != why.npos, why.c_str());
          }
          if (mixed) require(take(*a, 7) == "ok", "healthy sample lost");
          std::cout << (lost ? "lost" : "latched") << std::endl;
          continue;
        }
        auto status = take(*sub, i == 3 ? 2 : i);
        require(!setrlimit(RLIMIT_NOFILE, &saved), "restore reader");
        std::cout << status << std::endl;
      }
      if (set) require(rmw_destroy_wait_set(set) == RMW_RET_OK, "destroy wait set");
    }
  }
  rclcpp::shutdown();
}
