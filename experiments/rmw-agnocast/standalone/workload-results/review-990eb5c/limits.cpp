#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/int32.hpp>
#include <sys/resource.h>
#include <iostream>
#include <thread>

int main(int argc, char ** argv) {
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("wait_limit");
  auto sub = node->create_subscription<std_msgs::msg::Int32>("idle", 1, [](const std_msgs::msg::Int32 &) {});
  auto ctx = rcl_context_get_rmw_context(node->get_node_base_interface()->get_context()->get_rcl_context().get());
  auto set = rmw_create_wait_set(ctx, 2);
  auto guard = rmw_create_guard_condition(ctx);
  if (!set || !guard) return 1;
  auto reader = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get())->data;
  struct rlimit orig{};
  if (getrlimit(RLIMIT_NOFILE, &orig)) return 2;
  auto low = orig;
  low.rlim_cur = 0;
  bool ok = true;
  for (bool limited : {true, false}) {
    void *slot = reader, *token = guard->data;
    rmw_subscriptions_t subs{1,&slot};
    rmw_guard_conditions_t guards{1,&token};
    rmw_time_t timeout{1,0};
    std::thread wake([&] {
      std::this_thread::sleep_for(std::chrono::milliseconds(25));
      if (rmw_trigger_guard_condition(guard) != RMW_RET_OK) std::abort();
    });
    if (limited && setrlimit(RLIMIT_NOFILE,&low)) std::abort();
    auto ret = rmw_wait(&subs,&guards,nullptr,nullptr,nullptr,set,&timeout);
    if (limited && setrlimit(RLIMIT_NOFILE,&orig)) std::abort();
    wake.join();
    std::cout << "limited=" << limited << " ret=" << ret << " guard=" << !!token << " reader=" << !!slot;
    if (ret!=RMW_RET_OK) {
      std::cout << " " << rmw_get_error_string().str;
      rmw_reset_error();
      void *reset = guard->data;
      rmw_guard_conditions_t gs{1,&reset};
      if (rmw_wait(nullptr,&gs,nullptr,nullptr,nullptr,set,&timeout)!=RMW_RET_OK) std::abort();
    }
    std::cout << std::endl;
    ok &= ret==RMW_RET_OK && token && !slot;
  }
  if (rmw_destroy_guard_condition(guard) || rmw_destroy_wait_set(set)) return 3;
  rclcpp::shutdown();
  return ok ? 0 : 4;
}
