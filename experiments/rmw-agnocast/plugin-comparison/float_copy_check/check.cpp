#include "float_copy_check/msg/float_arrays.hpp"
#include <rclcpp/rclcpp.hpp>

#include <array>
#include <chrono>
#include <cstring>
#include <iostream>
#include <thread>

using Message = float_copy_check::msg::FloatArrays;
using namespace std::chrono_literals;

Message sample(unsigned seq)
{
  constexpr std::array<size_t, 6> bounded{0, 5, 1, 0, 3, 5};
  constexpr std::array<size_t, 6> lengths{0, 65536, 1, 0, 17, 4096};
  Message msg;
  msg.sequence = seq;
  msg.sentinel = 0xfedcba98U ^ seq;
  msg.bounded_values.resize(bounded.at(seq));
  msg.values.resize(lengths.at(seq));
  auto fill = [seq](auto & values, unsigned salt) {
    for (size_t j = 0; j < values.size(); ++j) {
      uint32_t bits = 0x3e800000U + 323U * j + seq + salt;
      if ((j + seq) % 7 == 0) bits = 0x7fc01234U;  // NaN payload.
      if ((j + seq) % 7 == 1) bits = 0x80000000U;  // Negative zero.
      std::memcpy(&values[j], &bits, sizeof(bits));
    }
  };
  fill(msg.fixed_values, 1);
  fill(msg.bounded_values, 7);
  fill(msg.values, 11);
  return msg;
}

template<class T>
bool equal_bits(const T & left, const T & right)
{
  return left.size() == right.size() &&
    (left.empty() || std::memcmp(&left.front(), &right.front(), left.size() * sizeof(float)) == 0);
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("float_copy_check");
  const auto deadline = std::chrono::steady_clock::now() + 12s;
  if (argc == 2 && std::string(argv[1]) == "write") {
    auto pub = node->create_publisher<Message>("float_copy", 10);
    while (pub->get_subscription_count() == 0) {
      if (std::chrono::steady_clock::now() >= deadline) return 1;
      std::this_thread::sleep_for(5ms);
    }
    for (unsigned seq = 0; seq < 6; ++seq) {
      auto msg = sample(seq);
      pub->publish(msg);
      std::this_thread::sleep_for(20ms);
    }
  } else {
    auto sub = node->create_subscription<Message>("float_copy", 10, [](Message::ConstSharedPtr){});
    Message received = sample(1);
    rclcpp::MessageInfo info;
    for (unsigned seq = 0; seq < 6; ++seq) {
      while (!sub->take(received, info)) {
        if (std::chrono::steady_clock::now() >= deadline) return 2;
        std::this_thread::sleep_for(1ms);
      }
      auto expected = sample(seq);
      if (received.sequence != seq || received.sentinel != expected.sentinel ||
          !equal_bits(received.fixed_values, expected.fixed_values) ||
          !equal_bits(received.bounded_values, expected.bounded_values) ||
          !equal_bits(received.values, expected.values)) return 3;
    }
    std::cout << "Verified all six local takes, including bit patterns and reused storage\n";
  }
  rclcpp::shutdown();
}
