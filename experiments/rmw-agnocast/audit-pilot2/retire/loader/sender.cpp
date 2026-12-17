#include <rclcpp/rclcpp.hpp>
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
int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("loader_sender");
  auto pub = node->create_publisher<Msg>("/loader", 1);
  until([&] {return pub->get_subscription_count() == 1;}, "no match");
  pub->publish(Msg{});
  until([&] {return !pub->get_subscription_count();}, "reader remained");
  rclcpp::shutdown();
  return 0;
}
