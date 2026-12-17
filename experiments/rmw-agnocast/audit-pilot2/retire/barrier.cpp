#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Msg = std_msgs::msg::UInt64;

void check(bool ok, const char * reason)
{
  if (!ok) {
    std::cerr << reason << " " << rmw_get_error_string().str << std::endl;
    std::_Exit(2);
  }
}

template<class F> void until(F ready, const char * reason)
{
  auto end = std::chrono::steady_clock::now() + 2s;
  while (!ready()) {
    check(std::chrono::steady_clock::now() < end, reason);
    std::this_thread::sleep_for(1ms);
  }
}

struct Gate {
  rmw_node_t * node;
  rmw_subscription_t * sub{};
  bool shutdown{}, finalize_here{}, deferred{};
  std::promise<void> retired, resume;
  static void receive(const void * opaque, size_t) {
    auto & g = *static_cast<Gate *>(const_cast<void *>(opaque));
    auto * ctx = g.node->context;
    check(rmw_destroy_subscription(g.node, g.sub) == RMW_RET_OK, "self destruction");
    if (g.shutdown) check(rmw_shutdown(ctx) == RMW_RET_OK, "shutdown inside callback");
    if (g.finalize_here) {
      check(rmw_destroy_node(g.node) == RMW_RET_OK, "callback node cleanup");
      if (g.deferred) {
        check(rmw_context_fini(ctx) == RMW_RET_OK && !ctx->impl, "defer context cleanup");
      } else {
        check(rmw_context_fini(ctx) == RMW_RET_ERROR && ctx->impl, "self finalization");
        std::string why = rmw_get_error_string().str;
        rmw_reset_error();
        check(why.find("retiring reader") != why.npos, "wrong context error");
      }
    }
    g.retired.set_value();
    g.resume.get_future().wait();
  }
  void attach(const char * topic) {
    rmw_subscription_options_t options{};
    auto ts = rosidl_typesupport_cpp::get_message_type_support_handle<Msg>();
    sub = rmw_create_subscription(node, ts, topic, &rmw_qos_profile_default, &options);
    check(sub, "subscribe");
    check(rmw_subscription_set_on_new_message_callback(sub, receive, this) == RMW_RET_OK, "register");
  }
  void wait() {
    check(retired.get_future().wait_for(2s) == std::future_status::ready, "no retirement");
  }
};

int main(int argc, char ** argv)
{
  if (argc != 2) return 1;
  std::string arm = argv[1];
  rclcpp::init(argc, argv);
  auto sender = std::make_shared<rclcpp::Node>("barrier_writer");
  auto a = sender->create_publisher<Msg>("/retire", 1);
  auto b = sender->create_publisher<Msg>("/peer", 1);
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
  a->get_subscription_count();
  auto tasks = count("/proc/self/task"), fds = count("/proc/self/fd");
  unsigned waited = 0;
  for (int i=0; i<20; ++i) {
    rmw_context_t ctx{};
    check(rmw_init(&owner->options, &ctx) == RMW_RET_OK, "init");
    auto * node = rmw_create_node(&ctx, "barrier_reader", "/");
    check(node, "create node");
    Gate first{node}, other{node};
    first.shutdown = i % 2;
    first.attach("/retire");
    other.attach("/peer");
    // Hold one worker in its callback after dropping the subscription.
    // The peer must retire independently.
    a->publish(Msg{});
    first.wait();
    b->publish(Msg{});
    other.wait();
    other.resume.set_value();
    until([&] { return b->get_subscription_count() == 0; }, "peer retirement stalled");
    check(rmw_destroy_node(node) == RMW_RET_OK, "destroy node");
    if (!first.shutdown) check(rmw_shutdown(&ctx) == RMW_RET_OK, "external shutdown");
    std::promise<void> entering;
    auto finish = std::async(std::launch::async, [&] {
      entering.set_value();
      return rmw_context_fini(&ctx);
    });
    entering.get_future().wait();
    waited += finish.wait_for(20ms) == std::future_status::timeout;
    first.resume.set_value();
    check(finish.wait_for(2s) == std::future_status::ready &&
      finish.get() == RMW_RET_OK && !ctx.impl, "context finish");
    until([&] { return a->get_subscription_count() == 0 &&
      count("/proc/self/task") == tasks && count("/proc/self/fd") == fds; }, "resources");
  }
  if (arm != "self-retire") {
    rmw_context_t ctx{};
    check(rmw_init(&owner->options, &ctx) == RMW_RET_OK, "self init");
    auto * node = rmw_create_node(&ctx, "self_finalize", "/");
    check(node, "self node");
    Gate only{node};
    only.shutdown = only.finalize_here = true;
    only.deferred = arm == "retire-final" || arm == "candidate";
    Gate peer{node};
    if (only.deferred) {
      peer.attach("/peer");
      b->publish(Msg{});
      peer.wait();
    }
    only.attach("/retire");
    a->publish(Msg{});
    only.wait();
    only.resume.set_value();
    if (only.deferred) {
      until([&] { return !a->get_subscription_count() && count("/proc/self/task") == tasks + 1; },
        "finalizing reader did not exit independently");
      peer.resume.set_value();
      until([&] { return !b->get_subscription_count() && count("/proc/self/task") == tasks &&
        count("/proc/self/fd") == fds; }, "last peer cleanup");
      std::cout << arm << " self_fini=ok last_peer=ok" << std::endl;
    } else {
      check(rmw_context_fini(&ctx) == RMW_RET_OK && !ctx.impl, "external retry");
      std::cout << arm << " self_fini=rejected external_retry=ok" << std::endl;
    }
  }
  std::cout << arm << " direct=" << bool(std::getenv("AGNOCAST_RMW_POLL_TOPIC"))
            << " trials=20 blocked=" << waited << " peer_completed=20" << std::endl;
  check(waited == (arm == "self-retire" ? 0u : 20u), "unexpected barrier");
  rclcpp::shutdown();
}
