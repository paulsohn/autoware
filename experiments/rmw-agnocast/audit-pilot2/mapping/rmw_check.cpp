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
    for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so"}) {
      require(paths.find("/work/candidate/install/" + lib) != paths.npos, lib.c_str());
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
      rlimit saved{};
      require(!getrlimit(RLIMIT_NOFILE, &saved), "getrlimit");
      std::cout << "ready" << std::endl;
      while (std::cin >> i && i) {
        if (i == -1) {
          rlimit limit{0, saved.rlim_max};
          require(!setrlimit(RLIMIT_NOFILE, &limit), "limit reader");
          std::cout << "armed" << std::endl;
          continue;
        }
        auto sub = i == 1 || i == 4 ? a : (i == 3 ? other : b);
        auto status = take(*sub, i == 3 ? 2 : i);
        require(!setrlimit(RLIMIT_NOFILE, &saved), "restore reader");
        std::cout << status << std::endl;
      }
    }
  }
  rclcpp::shutdown();
}
