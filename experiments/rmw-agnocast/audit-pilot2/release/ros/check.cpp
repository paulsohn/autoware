#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <dlfcn.h>
#include <fstream>
#include <iostream>
#include <thread>

using Msg = std_msgs::msg::UInt64;
using Sub = rclcpp::Subscription<Msg>::SharedPtr;

void check(bool ok, const char * what)
{
  if (!ok) throw std::runtime_error(what);
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 2;
  rclcpp::init(argc, argv);
  const std::string arm = argv[1], mode = argv[2];
  const bool direct = std::getenv("AGNOCAST_RMW_POLL_TOPIC");
  {
    auto node = std::make_shared<rclcpp::Node>("release_test", rclcpp::NodeOptions().enable_rosout(false));
    auto pub = node->create_publisher<Msg>("/release", 4);
    auto make = [&] { return node->create_subscription<Msg>("/release", 4, [](const Msg &) {}); };
    auto reader = make();
    auto peer = make();
    std::ifstream maps("/proc/self/maps");
    std::string paths((std::istreambuf_iterator<char>(maps)), {});
    for (std::string name : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
      std::string prefix = "candidate";
      if (arm != "installed" && name.find("rcl") != 0) prefix = "release/" + arm;
      auto path = "/work/" + prefix + "/install/" + name;
      check(paths.find(path) != paths.npos, path.c_str());
    }
    auto lib = dlopen(("/work/" + (arm == "installed" ? std::string("candidate") : "release/" + arm)
      + "/install/agnocastlib/lib/libagnocast.so").c_str(), RTLD_NOLOAD | RTLD_NOW);
    check(lib, "transport not loaded");
    auto inject = reinterpret_cast<void (*)(int)>(dlsym(lib, "audit_release_error"));
    check((arm == "stop") == bool(inject), "unexpected fixture");
    auto context = node->get_node_base_interface()->get_context()->get_rcl_context();
    auto set = rmw_create_wait_set(rcl_context_get_rmw_context(context.get()), 1);
    check(set, "wait set");
    auto wait = [&](const Sub & sub) {
      auto raw = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get());
      void * slot = raw->data;
      rmw_subscriptions_t subs{1, &slot};
      rmw_time_t limit{2, 0};
      auto status = rmw_wait(&subs, nullptr, nullptr, nullptr, nullptr, set, &limit);
      check(status == RMW_RET_OK && slot, "missing ready notification");
      return raw;
    };
    auto take = [&](const Sub & sub, uint64_t value) {
      bool taken = false;
      Msg result;
      check(rmw_take(wait(sub), &result, &taken, nullptr) == RMW_RET_OK &&
        taken && result.data == value, "missing sample");
    };
    for (unsigned i = 0; i < 30; ++i) {
      Msg m;
      m.data = i * 2 + 1;
      pub->publish(m);
      take(peer, m.data);
      auto raw = wait(reader);
      void * msg = nullptr;
      bool taken = false;
      check(rmw_take_loaned_message(raw, &msg, &taken, nullptr) == RMW_RET_OK &&
        taken && static_cast<Msg *>(msg)->data == m.data, "loan");
      std::thread release([&] {
        if (inject) inject(mode == "once" ? 1 : (mode == "invalid" ? -1 : 2));
        check(rmw_return_loaned_message_from_subscription(raw, msg) == RMW_RET_OK, "return");
      });
      release.join();
      if (mode == "persistent" || mode == "invalid") {
        Msg result;
        check(rmw_take(wait(reader), &result, &taken, nullptr) == RMW_RET_ERROR && !taken,
          "failure not visible to wait/take");
        const std::string error = rmw_get_error_string().str;
        rmw_reset_error();
        check(error.find("subscriber release failed") != error.npos, error.c_str());
      }
      reader.reset();
      reader = make();
      ++m.data;
      pub->publish(m);
      take(peer, m.data);
      take(reader, m.data);
    }
    check(rmw_destroy_wait_set(set) == RMW_RET_OK, "wait set destroy");
    dlclose(lib);
    std::cout << "PASS " << arm << " " << mode << " direct=" << direct << " cycles=30\n";
  }
  rclcpp::shutdown();
}
