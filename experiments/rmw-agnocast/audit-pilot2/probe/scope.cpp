#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <fstream>
#include <iostream>
#include <thread>

extern "C" uint32_t agnocast_get_borrowed_publisher_num();

void check_scope()
{
  if (agnocast_get_borrowed_publisher_num() != 0)
    throw std::runtime_error("publisher allocation scope escaped into application code");
}

template<class Message>
void check(rclcpp::Node & node, const std::string & topic)
{
  auto pub = node.create_publisher<Message>(topic, 4);
  if (!pub->can_loan_messages()) throw std::runtime_error("no loan support");
  auto first = pub->borrow_loaned_message();
  auto second = pub->borrow_loaned_message();
  check_scope();
  std::thread worker([&, send = std::move(first), cancel = std::move(second)]() mutable {
    check_scope();
    {
      auto discard = std::move(cancel);
      pub->publish(std::move(send));
      check_scope();
    }
    check_scope();
  });
  worker.join();
  check_scope();
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node("allocation_scope");
    std::ifstream maps("/proc/self/maps");
    std::string paths((std::istreambuf_iterator<char>(maps)), {});
    for (const auto * lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
      auto path = std::string("/work/candidate/install/") + lib;
      if (paths.find(path) == paths.npos) throw std::runtime_error("missing " + path);
      std::cout << path << std::endl;
    }
    check<std_msgs::msg::UInt64>(node, "inline_loan");
    check<std_msgs::msg::String>(node, "dynamic_loan");
  }
  rclcpp::shutdown();
}
