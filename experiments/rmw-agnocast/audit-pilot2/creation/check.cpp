#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <fcntl.h>
#include <sys/resource.h>
#include <fstream>
#include <iostream>

using Msg = std_msgs::msg::UInt64;
using namespace std::chrono_literals;

void check(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  {
    auto node = std::make_shared<rclcpp::Node>("creation_audit");
    auto pub = node->create_publisher<Msg>("/create", 1);
    auto make = [&] { return node->create_subscription<Msg>("/create", 1, [](const Msg &) {}); };
    make().reset();
    {
      std::ifstream maps("/proc/self/maps");
      std::string paths((std::istreambuf_iterator<char>(maps)), {});
      for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
          "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
        check(paths.find("/work/candidate/install/" + lib) != paths.npos, lib.c_str());
      }
    }
    rlimit saved{};
    check(!getrlimit(RLIMIT_NOFILE, &saved), "get limit");
    rlimit current{128, saved.rlim_max};
    check(!setrlimit(RLIMIT_NOFILE, &current), "set limit");
    auto free_slots = [] {
      int n = 0;
      for (int i = 0; i < 128; ++i) if (fcntl(i, F_GETFD) < 0 && errno == EBADF) ++n;
      return n;
    };
    std::this_thread::sleep_for(50ms);
    const int baseline = free_slots();
    unsigned transient = 0;
    auto recovered = [&] {
      auto end = std::chrono::steady_clock::now() + 1s;
      if (free_slots() != baseline) ++transient;
      while (free_slots() != baseline) {
        if (std::chrono::steady_clock::now() > end) {
          std::cerr << "baseline=" << baseline << " free=" << free_slots() << std::endl;
          return false;
        }
        std::this_thread::sleep_for(1ms);
      }
      return true;
    };
    for (int spare = 0; spare < 4; ++spare) {
      for (int i = 0; i < 25; ++i) {
        std::vector<int> held;
        for (int fd; (fd = open("/dev/null", O_RDONLY | O_CLOEXEC)) >= 0;) held.push_back(fd);
        check(errno == EMFILE && int(held.size()) >= spare, "fill descriptors");
        for (int j = 0; j < spare; ++j) {
          close(held.back());
          held.pop_back();
        }
        std::string error;
        try {
          make().reset();
        } catch (const std::exception & e) {
          error = e.what();
        }
        for (auto fd : held) close(fd);
        if (i == 0) std::cout << "spare=" << spare << " " << error << std::endl;
        check(!error.empty(), "unexpected creation success");
        check(recovered(), "descriptor count changed");
        check(pub->get_subscription_count() == 0, "stale match");
        auto sub = make();
        check(pub->get_subscription_count() == 1, "missing replacement");
        Msg msg;
        msg.data = i + 1;
        pub->publish(msg);
        rclcpp::MessageInfo info;
        Msg value;
        auto end = std::chrono::steady_clock::now() + 2s;
        while (!sub->take(value, info)) {
          check(std::chrono::steady_clock::now() < end, "missing sample");
          std::this_thread::sleep_for(1ms);
        }
        check(value.data == msg.data, "wrong sample");
        sub.reset();
        check(recovered() && pub->get_subscription_count() == 0, "cleanup");
      }
      std::cout << "PASS spare=" << spare << " replacements=25" << std::endl;
    }
    std::this_thread::sleep_for(50ms);
    check(recovered(), "final descriptor count");
    std::cout << "baseline=" << baseline << " final=" << free_slots()
              << " transient=" << transient << std::endl;
    check(!setrlimit(RLIMIT_NOFILE, &saved), "restore limit");
  }
  rclcpp::shutdown();
}
