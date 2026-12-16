#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>
#include <malloc.h>
#include <unistd.h>
#include <fstream>
#include <iostream>
using Msg = std_msgs::msg::String;

void sample(int cycle)
{
  auto info = mallinfo2();
  std::ifstream status("/proc/self/status");
  std::string line;
  while (std::getline(status, line)) {
    if (line.rfind("RssAnon:", 0) == 0) {
      std::cout << "sample " << cycle << " " << std::stol(line.substr(8)) << " "
                << info.uordblks << " " << info.hblkhd << std::endl;
    }
  }
}

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("endpoint_probe", rclcpp::NodeOptions().enable_rosout(false));
  const std::string mode = argv[1];
  const char * topic = "/pilot/churn";
  auto handle = rcl_node_get_rmw_handle(node->get_node_base_interface()->get_rcl_node_handle());
  auto type = rosidl_typesupport_cpp::get_message_type_support_handle<Msg>();
  auto opts = rmw_get_default_publisher_options();
  auto qos = rmw_qos_profile_default;
  qos.depth = 1;
  std::cout << "probe " << rmw_get_implementation_identifier() << " " << mode << std::endl;
  std::ifstream maps("/proc/self/maps");
  std::string line;
  while (std::getline(maps, line)) {
    if (line.find("r-xp") != std::string::npos &&
        (line.find("agnocast") != std::string::npos || line.find("librcl") != std::string::npos))
      std::cout << line.substr(line.find('/')) << std::endl;
  }
  for (int i=1; i<=std::stoi(argv[2]); ++i) {
    if (i%100 == 0 && access("/tmp/STOP", F_OK) == 0) break;
    if (mode == "rmw") {
      auto pub = rmw_create_publisher(handle, type, topic, &qos, &opts);
      if (!pub || rmw_destroy_publisher(handle, pub) != RMW_RET_OK) return 1;
    } else if (mode == "pub") {
      auto pub = node->create_publisher<Msg>(topic, 1);
    } else if (mode == "pair") {
      auto sub = node->create_subscription<Msg>(topic, 1, [](Msg::ConstSharedPtr) {});
      auto pub = node->create_publisher<Msg>(topic, 1);
      Msg msg;
      msg.data.assign(4096+i%997,'x');
      pub->publish(msg);
    } else return 2;
    if (i==100 || i%1000==0) sample(i);
    if (std::atoi(argv[3])) usleep(std::atoi(argv[3]));
  }
  node.reset();
  rclcpp::shutdown();
  malloc_trim(0);
  sample(-1);
}
