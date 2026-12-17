#include <rcl/init.h>
#include "rmw_agnocast.hpp"
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>

using namespace std::chrono_literals;
using Msg = std_msgs::msg::UInt64;

void check(bool ok, const char * msg)
{
  if (!ok) {
    std::cerr << msg << " " << rcl_get_error_string().str << std::endl;
    std::_Exit(2);
  }
}
template<class F> void until(F done, const char * msg)
{
  auto deadline = std::chrono::steady_clock::now() + 2s;
  while (!done()) {
    check(std::chrono::steady_clock::now() < deadline, msg);
    std::this_thread::sleep_for(1ms);
  }
}

using Cache = std::weak_ptr<rmw_agnocast::GraphCache>;
Cache observe(rcl_context_t * ctx)
{
  auto handle = rcl_context_get_rmw_context(ctx);
  return reinterpret_cast<rmw_agnocast::Context *>(handle->impl)->graph_cache;
}

struct Trial {
  bool external;
  rcl_context_t c = rcl_get_zero_initialized_context();
  rcl_node_t node = rcl_get_zero_initialized_node();
  rcl_subscription_t sub = rcl_get_zero_initialized_subscription();
  rclcpp::Context::SharedPtr cpp;
  rclcpp::Node::SharedPtr n;
  rclcpp::Subscription<Msg>::SharedPtr s;
  std::promise<void> done;
  rcl_ret_t rc = RCL_RET_OK;
  static void receive(const void * data, size_t) {
    auto & t = *static_cast<Trial *>(const_cast<void *>(data));
    check(rcl_subscription_fini(&t.sub, &t.node) == RCL_RET_OK, "subscription fini");
    check(rcl_node_fini(&t.node) == RCL_RET_OK, "node fini");
    check(rcl_shutdown(&t.c) == RCL_RET_OK, "shutdown");
    if (!t.external) t.rc = rcl_context_fini(&t.c);
    t.done.set_value();
  }
  Cache setup_c() {
    auto opts = rcl_get_zero_initialized_init_options();
    check(rcl_init_options_init(&opts, rcl_get_default_allocator()) == RCL_RET_OK, "init opts");
    check(rcl_init(0, nullptr, &opts, &c) == RCL_RET_OK, "init");
    check(rcl_init_options_fini(&opts) == RCL_RET_OK, "opts fini");
    auto no = rcl_node_get_default_options();
    check(rcl_node_init(&node, "child", "/", &c, &no) == RCL_RET_OK, "create node");
    auto so = rcl_subscription_get_default_options();
    auto ts = rosidl_typesupport_cpp::get_message_type_support_handle<Msg>();
    check(rcl_subscription_init(&sub, &node, ts, "/retire", &so) == RCL_RET_OK, "subscribe");
    check(rcl_subscription_set_on_new_message_callback(&sub, receive, this) == RCL_RET_OK, "notify");
    return observe(&c);
  }
  Cache setup_cpp() {
    cpp = std::make_shared<rclcpp::Context>();
    cpp->init(0, nullptr);
    n = std::make_shared<rclcpp::Node>("child", rclcpp::NodeOptions().context(cpp));
    s = n->create_subscription<Msg>("/retire", 1, [](const Msg &) {});
    s->set_on_new_message_callback([this](size_t) { release_cpp(); });
    return observe(cpp->get_rcl_context().get());
  }
  void release_cpp() {
    s.reset();
    n.reset();
    check(cpp->shutdown("last owner"), "context shutdown");
    if (!external) cpp.reset();
    done.set_value();
  }
};

int main(int argc, char ** argv)
{
  if (argc != 4) return 1;
  std::string arm = argv[1], api = argv[2], mode = argv[3];
  bool external = mode == "external";
  bool leak = !external && arm == "retire-slot";
  rclcpp::init(argc, argv);
  auto sender = std::make_shared<rclcpp::Node>("outer");
  auto pub = sender->create_publisher<Msg>("/retire", 1);
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
      "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
    auto path = "/work/" + (lib.find("rmw_") == 0 ? arm : "candidate") + "/install/" + lib;
    check(paths.find(path) != paths.npos, path.c_str());
  }
  maps.close();
  auto count = [](const char * dir) {
    using It = std::filesystem::directory_iterator;
    return std::distance(It(dir), It{});
  };
  pub->get_subscription_count();
  auto fds = count("/proc/self/fd"), tasks = count("/proc/self/task");
  unsigned errors = 0;
  std::vector<Cache> caches;
  for (int i = 0; i < 10; ++i) {
    Trial t{external};
    auto future = t.done.get_future();
    caches.push_back(api == "rcl" ? t.setup_c() : t.setup_cpp());
    check(!caches.back().expired(), "missing cache");
    pub->publish(Msg{});
    check(future.wait_for(2s) == std::future_status::ready, "callback");
    if (api == "rcl") {
      if (external) t.rc = rcl_context_fini(&t.c);
      errors += t.rc != RCL_RET_OK;
      check(!t.c.impl, "live rcl handle");
      check(rcl_context_fini(&t.c) == RCL_RET_OK, "repeat fini");
    } else {
      if (external) t.cpp.reset();
      check(!t.cpp, "context still owned");
    }
    until([&] { return !pub->get_subscription_count() && count("/proc/self/task") == tasks; },
      "reader worker remained");
    if (!leak) until([&] { return caches.back().expired(); }, "context retained");
  }
  std::this_thread::sleep_for(50ms);
  auto alive = std::count_if(caches.begin(), caches.end(), [](auto & p) { return !p.expired(); });
  std::cout << arm << " " << api << " " << mode << " direct=" <<
    bool(std::getenv("AGNOCAST_RMW_POLL_TOPIC")) << " trials=10 live_caches=" << alive
    << " fd_delta=" << count("/proc/self/fd") - fds << " rcl_errors=" << errors << std::endl;
  if (!leak) check(count("/proc/self/fd") == fds, "descriptor retained");
  check(alive == (leak ? 10 : 0), "unexpected live contexts");
  if (api == "rcl") check(errors == (leak ? 10u : 0u), "unexpected status");
  rclcpp::shutdown();
}
