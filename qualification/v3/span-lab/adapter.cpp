#include "stats.hpp"
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <std_msgs/msg/int64.hpp>
#include <sys/socket.h>
#include <sys/wait.h>
#include <cstring>
#include <thread>

using namespace std::chrono_literals;
template <class Message> int run(size_t size) {
  int ends[2];
  require(!socketpair(AF_UNIX, SOCK_SEQPACKET, 0, ends), "control");
  pid_t child = fork();
  require(child >= 0, "fork");
  alarm(45);
  int fd = ends[child != 0];
  close(ends[child == 0]);
  auto signal = [fd](int64_t n) { require(send(fd, &n, 8, MSG_NOSIGNAL) == 8, "ack"); };
  auto wait = [fd]() {
    int64_t n;
    require(recv(fd, &n, 8, 0) == 8, "wait");
    return n;
  };
  rclcpp::init(0, nullptr);
  require(std::string(rmw_get_implementation_identifier()) == "rmw_iceoryx2_cxx", "implementation");
  auto node = std::make_shared<rclcpp::Node>(child ? "listener" : "talker",
                                             rclcpp::NodeOptions()
                                                 .start_parameter_services(false)
                                                 .start_parameter_event_publisher(false)
                                                 .enable_rosout(false));
  if (!child) {
    auto pub = node->create_publisher<Message>("/frame", 3);
    auto fixed = node->create_publisher<std_msgs::msg::Int64>("/number", 3);
    std::cerr << "can_loan dynamic=" << pub->can_loan_messages()
              << " fixed=" << fixed->can_loan_messages() << '\n';
    require(!pub->can_loan_messages() && fixed->can_loan_messages(), "loan capability");
    require(wait() == -1, "startup");
    std::this_thread::sleep_for(300ms);
    for (int i = 0; i < 60; i++) {
      Message msg;
      msg.data.resize(size);
      std::memset(msg.data.data(), i, size);
      int64_t before = now_ns();
      pub->publish(msg);
      signal(before);
      require(wait() == i, "sequence");
    }
    rclcpp::shutdown();
    return 0;
  }
  auto sub = node->create_subscription<Message>("/frame", 3, [](const Message &) {});
  signal(-1);
  std::vector<int64_t> delivery;
  Usage start;
  for (int i = 0; i < 60; i++) {
    Message msg;
    rclcpp::MessageInfo info;
    auto stamp = wait();
    while (!sub->take(msg, info))
      std::this_thread::yield();
    auto elapsed = now_ns() - stamp;
    require(msg.data.size() == size &&
                std::all_of(msg.data.begin(), msg.data.end(), [=](auto n) { return i == n; }),
            "decode");
    if (i >= 10)
      delivery.push_back(elapsed);
    if (i == 9)
      start = Usage();
    signal(i);
  }
  Usage end;
  int status;
  require(waitpid(child, &status, 0) == child && status == 0, "child");
  std::cout << size;
  report(delivery);
  resources(start, end);
  std::cout << '\n';
  rclcpp::shutdown();
  return 0;
}
int main(int argc, char **argv) {
  if (argc == 2 && std::string(argv[1]) == "image")
    return run<sensor_msgs::msg::Image>(4194304);
  return run<sensor_msgs::msg::PointCloud2>(1048576);
}
