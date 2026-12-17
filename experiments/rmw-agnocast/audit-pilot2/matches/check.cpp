#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <fcntl.h>
#include <sys/resource.h>
#include <fstream>
#include <iostream>

using Msg = std_msgs::msg::UInt64;
using namespace std::chrono_literals;

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  rclcpp::init(argc, argv);
  {
    std::string arm = argv[1], role = argv[2];
    auto node = std::make_shared<rclcpp::Node>("match_" + role);
    std::ifstream maps("/proc/self/maps");
    std::string paths((std::istreambuf_iterator<char>(maps)), {});
    for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
      std::string prefix = lib.find("rmw_") == 0 ? arm : "candidate";
      if (paths.find("/work/" + prefix + "/install/" + lib) == paths.npos) return 2;
    }
    maps.close();
    int cmd;
    if (role == "peer") {
      std::cout << "ready" << std::endl;
      std::cin >> cmd;
      auto sub = node->create_subscription<Msg>("/matched", 1, [](const Msg &) {});
      std::cout << "joined" << std::endl;
      std::cin >> cmd;
      auto extra = node->create_publisher<Msg>("/other", 1);
      std::cout << "changed" << std::endl;
      std::cin >> cmd;
    } else {
      int calls = 0;
      rclcpp::PublisherOptions options;
      options.event_callbacks.matched_callback = [&](rclcpp::MatchedInfo & info) {
        if (info.current_count == 1) ++calls;
      };
      auto pub = node->create_publisher<Msg>("/matched", 1, options);
      rclcpp::executors::SingleThreadedExecutor exec;
      exec.add_node(node);
      auto spin = [&](auto duration) {
        auto end = std::chrono::steady_clock::now() + duration;
        do exec.spin_once(5ms); while (std::chrono::steady_clock::now() < end);
      };
      spin(80ms);
      if (pub->get_subscription_count()) return 3;
      rlimit saved{};
      if (getrlimit(RLIMIT_NOFILE, &saved)) return 4;
      rlimit current{128, saved.rlim_max};
      if (setrlimit(RLIMIT_NOFILE, &current)) return 5;
      std::vector<int> held;
      if (role != "normal") {
        for (int fd; (fd = open("/dev/null", O_RDONLY | O_CLOEXEC)) >= 0;) held.push_back(fd);
        if (errno != EMFILE) return 6;
      }
      std::cout << "ready" << std::endl;
      std::cin >> cmd;
      const bool extended = std::getenv("EXTENDED_MATCH_CHECK");
      std::this_thread::sleep_for(extended ? 2200ms : 200ms);
      for (auto fd : held) close(fd);
      if (setrlimit(RLIMIT_NOFILE, &saved)) return 7;
      spin(extended ? 1500ms : 500ms);
      std::cout << pub->get_subscription_count() << " " << calls << std::endl;
      std::cin >> cmd;
      spin(150ms);
      std::cout << pub->get_subscription_count() << " " << calls << std::endl;
    }
  }
  rclcpp::shutdown();
}
