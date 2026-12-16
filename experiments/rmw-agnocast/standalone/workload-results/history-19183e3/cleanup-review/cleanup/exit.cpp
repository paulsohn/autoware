#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <chrono>
#include <fstream>
#include <thread>

using namespace std::chrono_literals;
template <class Condition>
void wait_for(Condition ready) {
  for (int i = 0; i < 5000; ++i) {
    if (ready()) return;
    std::this_thread::sleep_for(1ms);
  }
  throw std::runtime_error("reader timeout");
}

int main(int argc, char ** argv) {
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node("exiting");
    auto pub = node.create_publisher<sensor_msgs::msg::Image>("crash", 1);
    wait_for([&] { return pub->get_subscription_count() == 1; });
    sensor_msgs::msg::Image image;
    image.data.resize(1 << 20, 1);
    pub->publish(image);
    wait_for([] { return std::ifstream("taken").good(); });
  }
  rclcpp::shutdown();
  // The other process releases the view only after this process exits.
}
