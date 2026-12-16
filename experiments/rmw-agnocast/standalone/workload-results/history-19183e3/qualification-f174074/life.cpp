#include <cstring>
#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_utils.hpp>
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>
#include <algorithm>
#include <iostream>
#include <thread>

constexpr size_t MiB = 1u << 20;
void require(bool ok, const char * why) {
  if (!ok) throw std::runtime_error(why);
}
#include "snapshot.hpp"

long now(clockid_t clock = CLOCK_MONOTONIC) {
  timespec t{};
  require(clock_gettime(clock, &t) == 0, "clock");
  return t.tv_sec * 1000000000L + t.tv_nsec;
}

void report(const char * label, std::vector<long> & series) {
  std::sort(series.begin(), series.end());
  std::cout << " " << label << "=" << series[series.size()/2] << ","
            << series[series.size()*95/100];
}

// A single outstanding message per exchange. Include copy-out but exclude validation.
void stream(rclcpp::Node & node, int bytes) {
  using Msg = std_msgs::msg::String;
  auto sub = node.create_subscription<Msg>("stream", 1, [](const Msg &) {});
  auto pub = node.create_publisher<Msg>("stream", 1);
  rclcpp::WaitSet wait;
  wait.add_subscription(sub);
  Msg sent, got;
  sent.data.assign(bytes, 'x');
  rclcpp::MessageInfo info;
  int n = bytes == 8 ? 5000 : 512;
  std::vector<long> delivery(n);
  long cpu = 0, total = 0;
  for (int i = -50; i < n; ++i) {
    int64_t sequence = i;
    std::memcpy(sent.data.data(), &sequence, sizeof(sequence));
    if (i == 0) cpu = now(CLOCK_PROCESS_CPUTIME_ID);
    const auto start = now();
    pub->publish(sent);
    require(wait.wait(std::chrono::seconds(2)).kind() == rclcpp::WaitResultKind::Ready, "wait");
    require(sub->take(got, info), "take");
    const auto elapsed = now() - start;
    require(got.data.size() == sent.data.size() &&
            !std::memcmp(got.data.data(), &sequence, sizeof(sequence)) && got.data.back() == sent.data.back(), "sequence");
    if (i >= 0) {
      delivery[i] = elapsed;
      total += elapsed;
    }
  }
  cpu = now(CLOCK_PROCESS_CPUTIME_ID) - cpu;
  std::cout << "STREAM bytes=" << bytes << " n=" << n << " cpu=" << cpu/n
            << " mean=" << total/n;
  report("delivery", delivery);
  std::cout << std::endl;
}

// Time the public RMW boundary, excluding rclcpp graph setup and message construction.
int main(int argc, char ** argv) {
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node("lifecycle", rclcpp::NodeOptions().enable_rosout(false)
          .start_parameter_services(false).start_parameter_event_publisher(false));
    if (argc == 2) {
      stream(node, std::stoi(argv[1]));
    } else {
      auto * owner = rcl_node_get_rmw_handle(node.get_node_base_interface()->get_rcl_node_handle());
      using Msg = std_msgs::msg::String;
      auto ts = rosidl_typesupport_cpp::get_message_type_support_handle<Msg>();
      auto qos = rclcpp::QoS(1).get_rmw_qos_profile();
      rmw_publisher_options_t opts{};
      snapshot("before", 0);
      for (int bytes : {0, 8, 262144}) {
        int n = bytes > 8 ? 256 : 1000;
        Msg msg;
        msg.data.assign(bytes, 'x');
        std::vector<long> create(n), publish(n), close(n);
        auto cpu = now(CLOCK_PROCESS_CPUTIME_ID);
        for (int i = 0; i < n; ++i) {
          auto a = now();
          auto * pub = rmw_create_publisher(owner, ts, "/churn", &qos, &opts);
          auto b = now();
          require(pub != nullptr, "publisher");
          if (bytes) require(!rmw_publish(pub, &msg, nullptr), "publish");
          auto c = now();
          require(!rmw_destroy_publisher(owner, pub), "destroy");
          auto d = now();
          create[i] = b-a;
          publish[i] = c-b;
          close[i] = d-c;
        }
        // Include asynchronous cleanup CPU, exclude snapshot and sorting costs.
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
        cpu = now(CLOCK_PROCESS_CPUTIME_ID) - cpu;
        auto s = snapshot("after", bytes);
        std::cout << "LIFE bytes=" << bytes << " n=" << n << " cpu=" << cpu/n
                  << " used=" << s.used << " live=" << s.live;
        report("create", create);
        report("publish", publish);
        report("close", close);
        std::cout << std::endl;
      }
    }
  }
  rclcpp::shutdown();
}
