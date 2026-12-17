#include <rmw/rmw.h>
#include <rmw/qos_profiles.h>
#include <rosidl_typesupport_cpp/message_type_support.hpp>
#include <thread>
#include <std_msgs/msg/u_int64.hpp>
#include <rcutils/strdup.h>
#include <dlfcn.h>
#include <filesystem>
#include <future>
#include <fstream>
#include <iostream>
using namespace std::chrono_literals;
using Msg = std_msgs::msg::UInt64;

void require(bool ok, const char * why)
{
  if (!ok) {
    std::cerr << why << std::endl;
    std::_Exit(3);
  }
}
template<class F> void until(F ok, const char * why)
{
  auto deadline = std::chrono::steady_clock::now() + 4s;
  while (!ok()) {
    require(std::chrono::steady_clock::now() < deadline, why);
    std::this_thread::sleep_for(1ms);
  }
}
void * lib;
template<class F> F symbol(const char * name)
{
  auto fn = reinterpret_cast<F>(dlsym(lib, name));
  require(fn != nullptr, name);
  return fn;
}
#define CALL(name) symbol<decltype(&name)>(#name)

std::atomic<bool> returned{};
struct Receiver
{
  rmw_context_t ctx{};
  rmw_node_t * node{};
  rmw_subscription_t * sub{};
  std::promise<void> closed, release;
  void finish()
  {
    require(CALL(rmw_destroy_subscription)(node, sub) == 0, "destroy subscription");
    require(CALL(rmw_destroy_node)(node) == 0, "destroy node");
    require(CALL(rmw_shutdown)(&ctx) == 0, "shutdown");
    require(CALL(rmw_context_fini)(&ctx) == 0 && !ctx.impl, "fini");
  }
  static void receive(const void * data, size_t)
  {
    auto & r = *static_cast<Receiver *>(const_cast<void *>(data));
    r.finish();
    r.closed.set_value();
    r.release.get_future().wait();
    returned = true;
  }
};

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  std::string mode = argv[1];
  auto resident = [&] {
    auto * handle = dlopen(argv[2], RTLD_LAZY | RTLD_NOLOAD);
    if (handle) dlclose(handle);
    return handle != nullptr;
  };
  require(!resident(), "already loaded");
  lib = dlopen(argv[2], RTLD_NOW | RTLD_LOCAL);
  require(lib != nullptr, "open");
  if (mode == "empty") {
    require(dlclose(lib) == 0, "close");
    std::cout << mode << " resident=" << resident() << std::endl;
    return 0;
  }
  auto tasks = [] {
    using It = std::filesystem::directory_iterator;
    return std::distance(It("/proc/self/task"), It{});
  };
  auto count = tasks();
  Receiver r;
  rmw_init_options_t init{};
  require(CALL(rmw_init_options_init)(&init, rcutils_get_default_allocator()) == 0, "opts");
  init.enclave = rcutils_strdup("/", init.allocator);
  require(CALL(rmw_init)(&init, &r.ctx) == 0, "init");
  require(CALL(rmw_init_options_fini)(&init) == 0, "opts fini");
  r.node = CALL(rmw_create_node)(&r.ctx, "loader_receiver", "/");
  require(r.node, "node");
  rmw_subscription_options_t opts{};
  r.sub = CALL(rmw_create_subscription)(r.node,
    rosidl_typesupport_cpp::get_message_type_support_handle<Msg>(), "/loader", &rmw_qos_profile_default, &opts);
  require(r.sub, "subscription");
  if (mode == "inline" || mode == "exit") {
    if (mode == "exit") {
      std::atexit([] {
        require(returned, "process finalizer skipped worker");
        std::cout << "exit callback_returned=1" << std::endl;
      });
    }
    require(CALL(rmw_subscription_set_on_new_message_callback)(r.sub, Receiver::receive, &r) == 0, "register");
    std::ofstream(std::getenv("LOADER_READY")) << "ready";
    require(r.closed.get_future().wait_for(4s) == std::future_status::ready, "notification");
  } else {
    r.finish();
  }
  require(dlclose(lib) == 0, "close");
  auto mapped = resident();
  if (mode == "inline" || mode == "exit") {
    require(mapped, "middleware unloaded");
    if (mode == "exit") {
      static auto * receiver = &r;
      std::atexit([] { receiver->release.set_value(); });
      std::exit(0);
    }
    r.release.set_value();
  }
  until([&] { return tasks() == count; }, "worker remained");
  std::cout << mode << " resident=" << mapped << " tasks_restored=1" << std::endl;
}
