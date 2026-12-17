#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Msg = std_msgs::msg::UInt64;
void check(bool ok, const char * message)
{
  if (!ok) {
    std::cerr << message << " " << rmw_get_error_string().str << std::endl;
    std::_Exit(2);
  }
}
struct Listener {
  rmw_node_t * node{};
  rmw_subscription_t * sub{};
  rmw_event_t event{};
  std::promise<void> retired;
  std::shared_future<void> resume;

  static void notify(const void * data, size_t) {
    auto & item = *static_cast<Listener *>(const_cast<void *>(data));
    if (item.event.data) {
      check(rmw_event_set_callback(&item.event, nullptr, nullptr) == RMW_RET_OK, "clear loss");
      check(rmw_event_fini(&item.event) == RMW_RET_OK, "event fini");
    }
    check(rmw_destroy_subscription(item.node, item.sub) == RMW_RET_OK, "drop reader");
    item.retired.set_value();
    item.resume.wait();
  }
};
int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  std::string arm = argv[1];
  const bool loss = std::string(argv[2]) == "loss";
  rclcpp::init(argc, argv);
  auto sender = std::make_shared<rclcpp::Node>("group_sender");
  auto pub = sender->create_publisher<Msg>("/group", rclcpp::QoS(2).transient_local());
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
      "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
    auto path = "/work/" + (lib.find("rmw_") == 0 ? arm : "candidate") + "/install/" + lib;
    check(paths.find(path) != paths.npos, path.c_str());
  }
  maps.close();
  auto base = sender->get_node_base_interface()->get_context()->get_rcl_context();
  auto * owner = rcl_context_get_rmw_context(base.get());
  auto count = [](const char * dir) {
    using Iter = std::filesystem::directory_iterator;
    return std::distance(Iter(dir), Iter{});
  };
  pub->get_subscription_count();
  auto tasks = count("/proc/self/task"), fds = count("/proc/self/fd");
  const unsigned n = loss ? 1 : 16;
  for (unsigned trial = 0; trial < 20; ++trial) {
    rmw_context_t ctx{};
    check(rmw_init(&owner->options, &ctx) == RMW_RET_OK, "init");
    auto * node = rmw_create_node(&ctx, "group_reader", "/");
    check(node, "node");
    std::promise<void> release;
    auto gate = release.get_future().share();
    std::vector<Listener> readers(n);
    for (auto & item : readers) {
      item.node = node;
      item.resume = gate;
      rmw_subscription_options_t opts{};
      auto qos = rmw_qos_profile_default;
      if (loss) {
        qos.durability = RMW_QOS_POLICY_DURABILITY_TRANSIENT_LOCAL;
        qos.history = RMW_QOS_POLICY_HISTORY_KEEP_ALL;
      }
      auto ts = rosidl_typesupport_cpp::get_message_type_support_handle<Msg>();
      item.sub = rmw_create_subscription(node, ts, "/group", &qos, &opts);
      check(item.sub, "subscription");
      if (loss) {
        check(rmw_subscription_event_init(&item.event, item.sub, RMW_EVENT_MESSAGE_LOST) ==
          RMW_RET_OK, "loss init");
        check(rmw_event_set_callback(&item.event, Listener::notify, &item) == RMW_RET_OK,
          "loss register");
      } else {
        check(rmw_subscription_set_on_new_message_callback(item.sub, Listener::notify, &item) ==
          RMW_RET_OK, "register");
      }
    }
    pub->publish(Msg{});
    if (loss) pub->publish(Msg{});
    for (auto & item : readers)
      check(item.retired.get_future().wait_for(2s) == std::future_status::ready, "callback");
    check(rmw_destroy_node(node) == RMW_RET_OK, "destroy node");
    check(rmw_shutdown(&ctx) == RMW_RET_OK, "shutdown");
    release.set_value();
    if (loss) {
      // Do not finalize a context with a stranded reader in the queue experiment.
      auto deadline = std::chrono::steady_clock::now() + 2s;
      while (pub->get_subscription_count()) {
        if (std::chrono::steady_clock::now() > deadline) {
          std::cerr << "stranded loss reader matches=" << pub->get_subscription_count() << std::endl;
          std::_Exit(4);
        }
        std::this_thread::sleep_for(1ms);
      }
    }
    check(rmw_context_fini(&ctx) == RMW_RET_OK, "finalize");
    auto end = std::chrono::steady_clock::now() + 1s;
    while (pub->get_subscription_count() || count("/proc/self/task") != tasks ||
        count("/proc/self/fd") != fds) {
      if (std::chrono::steady_clock::now() >= end) {
        std::cerr << "remaining matches=" << pub->get_subscription_count() << " tasks="
                  << count("/proc/self/task") - tasks << " fds=" << count("/proc/self/fd") - fds
                  << std::endl;
        return 3;
      }
      std::this_thread::sleep_for(1ms);
    }
    if (loss) pub = sender->create_publisher<Msg>("/group", rclcpp::QoS(2).transient_local());
  }
  std::cout << "PASS " << arm << " " << argv[2] << " contexts=20 readers=" << 20*n << std::endl;
  rclcpp::shutdown();
}
