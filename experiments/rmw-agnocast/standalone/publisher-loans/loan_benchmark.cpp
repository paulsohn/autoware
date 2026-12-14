// Run one writer and one reader in separate processes on the same Linux host.
#include <agnocast_buffer/agnocast_buffer.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <thread>

using Image = sensor_msgs::msg::Image;
using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;

constexpr unsigned frames = 240;
int64_t now_ns()
{
  return std::chrono::duration_cast<std::chrono::nanoseconds>(
    Clock::now().time_since_epoch()).count();
}

size_t payload(unsigned seq, bool variable)
{
  constexpr size_t sizes[] = {512, 512, 256, 512, 64, 64};
  return 1024 * sizes[variable ? seq % 6 : 0];
}

int main(int argc, char ** argv)
{
  if (argc != 5) return 1;
  const bool writer = std::string(argv[1]) == "writer";
  const bool variable = std::string(argv[2]) == "variable";
  const bool enabled = std::string(argv[3]) == "loan";
  const std::string topic = argv[4];
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>(writer ? "image_source" : "image_sink");
  if (writer) {
    auto pub = node->create_publisher<Image>(topic, 8);
    if (pub->can_loan_messages() != enabled) return 2;
    const auto deadline = Clock::now() + 5s;
    while (!pub->get_subscription_count()) {
      if (Clock::now() > deadline) return 3;
      std::this_thread::sleep_for(5ms);
    }
    auto start = Clock::now() + 50ms;
    for (unsigned i = 0; i < frames; ++i) {
      std::this_thread::sleep_until(start + i * 20ms);
      const auto before = now_ns();
      auto loan = pub->borrow_loaned_message();
      auto & image = loan.get();
      image.width = image.step = 1024;
      image.height = payload(i, variable) / image.width;
      image.encoding = "mono8";
      image.header.stamp.sec = i;
      image.data.resize(payload(i, variable));
      std::fill(image.data.begin(), image.data.end(), i);
      const auto address = reinterpret_cast<uintptr_t>(image.data.data());
      const auto ready = now_ns();
      pub->publish(std::move(loan));
      const auto sent = now_ns();
      std::cout << "W " << i << ' ' << address << ' ' << before << ' ' << ready << ' ' << sent << '\n';
    }
    std::this_thread::sleep_for(100ms);
  } else {
    rclcpp::SubscriptionOptions options;
    options.acceptable_buffer_backends = agnocast_buffer::backend;
    unsigned count = 0;
    auto sub = node->create_subscription<Image>(
      topic, 8, [&](Image::ConstSharedPtr msg) {
        const auto entered = now_ns();
        auto bytes = agnocast_buffer::try_share(msg->data);
        if (!bytes || msg->header.stamp.sec != static_cast<int>(count) ||
            bytes->size() != payload(count, variable) ||
            !std::all_of(bytes->begin(), bytes->end(), [&](uint8_t byte) { return byte == count; }))
          throw std::runtime_error("unexpected image");
        std::cout << "R " << count << ' ' << reinterpret_cast<uintptr_t>(bytes->data())
                  << ' ' << entered << '\n';
        ++count;
      }, options);
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(node);
    const auto deadline = Clock::now() + 12s;
    while (count < frames && Clock::now() < deadline) executor.spin_once(100ms);
    if (count != frames) return 4;
  }
  node.reset();
  rclcpp::shutdown();
}
