#include <agnocast/agnocast.hpp>
#include <agnocast/agnocast_callback_isolated_executor.hpp>
#include <agnocast/bridge/agnocast_bridge_loader.hpp>

#include <sensor_msgs/msg/laser_scan.hpp>

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>
using Scan = sensor_msgs::msg::LaserScan;
using Clock = std::chrono::steady_clock;
constexpr int count = 72;
constexpr char topic[] = "/scan_compare";
int main(int argc, char ** argv)
{
  const std::string role = argv[1], direction = argv[2];
  const size_t size = std::stoul(argv[3]);
  const bool native = std::string(argv[4]) == "native";
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("probe_" + role);
  const auto qos = rclcpp::QoS(10).reliable();
  if (role == "bridge") {
    agnocast::BridgeLoader loader(node->get_logger());
    auto entity =
      direction == "export"
        ? loader.create_a2r_pubsub_bridge(node, topic, "sensor_msgs/msg/LaserScan", qos)
        : loader.create_r2a_pubsub_bridge(node, topic, "sensor_msgs/msg/LaserScan", qos);
    agnocast::CallbackIsolatedAgnocastExecutor exec;
    exec.add_callback_group(entity.callback_group, node->get_node_base_interface());
    std::puts("READY");
    std::fflush(stdout);
    exec.spin();
  } else if (role == "reader") {
    int expected = 0;
    auto receive = [&](const Scan & msg) {
      auto age =
        Clock::now().time_since_epoch() - (std::chrono::seconds(msg.header.stamp.sec) +
                                           std::chrono::nanoseconds(msg.header.stamp.nanosec));
      if (msg.range_min != expected || msg.ranges.size() != size) std::abort();
      for (size_t i = 0; i < size; ++i)
        if (msg.ranges[i] != static_cast<float>(i + expected)) std::abort();
      std::printf(
        "sample %d %ld\n", expected,
        std::chrono::duration_cast<std::chrono::nanoseconds>(age).count());
      if (++expected == count) {
        std::fflush(stdout);
        rclcpp::shutdown();
      }
    };
    if (native) {
      agnocast::CallbackIsolatedAgnocastExecutor exec;
      auto sub = std::make_shared<agnocast::Subscription<Scan>>(
        node.get(), topic, qos, [&](agnocast::ipc_shared_ptr<const Scan> msg) { receive(*msg); },
        agnocast::SubscriptionOptions{}, agnocast::SubscriptionRole::AgnocastOnly);
      exec.add_node(node);
      exec.spin();
    } else {
      auto sub = node->create_subscription<Scan>(
        topic, qos, [&](Scan::ConstSharedPtr msg) { receive(*msg); });
      rclcpp::spin(node);
    }
  } else {
    auto run = [&](auto publish) {
      std::this_thread::sleep_for(std::chrono::seconds(2));
      for (int seq = 0; seq < count; ++seq) {
        Scan msg;
        msg.range_min = seq;
        msg.ranges.resize(size);
        for (size_t i = 0; i < size; ++i) msg.ranges[i] = static_cast<float>(seq + i);
        auto ns =
          std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now().time_since_epoch())
            .count();
        msg.header.stamp.sec = ns / 1000000000;
        msg.header.stamp.nanosec = ns % 1000000000;
        publish(msg);
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
      }
    };
    if (native) {
      agnocast::Publisher<Scan> pub(
        node.get(), topic, qos, {}, agnocast::PublisherRole::AgnocastOnly);
      run([&](Scan & msg) {
        auto loan = pub.borrow_loaned_message();
        *loan = msg;
        pub.publish(std::move(loan));
      });
    } else {
      auto pub = node->create_publisher<Scan>(topic, qos);
      if (std::getenv("BENCH_SCAN_LOAN_WRITER")) {
        if (!pub->can_loan_messages()) throw std::runtime_error("RMW loan unavailable");
        run([&](Scan & msg) {
          auto loan = pub->borrow_loaned_message();
          loan.get() = msg;
          pub->publish(std::move(loan));
        });
      } else {
        run([&](Scan & msg) { pub->publish(msg); });
      }
    }
  }
  if (rclcpp::ok()) rclcpp::shutdown();
}
