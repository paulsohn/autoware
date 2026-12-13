// Experiment worker for one explicitly typed network export.
#include <rclcpp/rclcpp.hpp>

#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cerrno>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <optional>
#include <thread>
#include <vector>

using namespace std::chrono_literals;

bool read_exact(void * output, size_t remaining, bool allow_boundary_eof = false)
{
  auto * bytes = static_cast<uint8_t *>(output);
  while (remaining) {
    const auto n = recv(STDIN_FILENO, bytes, remaining, 0);
    if (n < 0 && errno == EINTR) continue;
    if (n == 0 && bytes == output && allow_boundary_eof) return false;
    if (n <= 0) throw std::runtime_error("source disconnected during frame read");
    bytes += n;
    remaining -= n;
  }
  return true;
}

int main(int argc, char ** argv)
{
  if (argc != 6) return 2;
  const std::string type = argv[1], topic = argv[2];
  const bool lazy = std::string(argv[5]) == "lazy";
  rclcpp::init(0, nullptr);
  auto node =
    std::make_shared<rclcpp::Node>("rmw_agnocast_gateway_destination_" + std::to_string(getpid()));
  rclcpp::QoS qos(std::stoul(argv[3]));
  if (std::string(argv[4]) == "best_effort") qos.best_effort();
  auto pub = node->create_generic_publisher(topic, type, qos);
  std::optional<bool> matched;
  std::chrono::steady_clock::time_point last_demand;
  auto demand = [&]() {
    const auto now = std::chrono::steady_clock::now();
    const bool active = pub->get_subscription_count() > 0;
    if (active)
      last_demand = now;
    else if (matched.value_or(false) && now - last_demand < 250ms)
      return;
    if (matched == active) return;
    const char value = active ? '1' : '0';
    if (send(0, &value, 1, MSG_NOSIGNAL) != 1) {
      rclcpp::shutdown();
      return;
    }
    matched = active;
    std::cout << "destination demand=" << value << " topic=" << topic << std::endl;
  };
  auto timer = lazy ? node->create_wall_timer(50ms, demand) : nullptr;
  int ready = std::stoi(std::getenv("RMW_AGNOCAST_ENDPOINT_READY_FD"));
  if (write(ready, "+", 1) != 1) return 2;
  close(ready);
  std::cout << "cpp destination ready type=" << type << std::endl;
#ifdef TRACE_SCAN
  // Fixture-only clock join with the timestamp embedded in little-endian LaserScan CDR.
  auto now_ns = [] {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(
             std::chrono::steady_clock::now().time_since_epoch())
      .count();
  };
  struct Timing
  {
    int64_t start, received, published;
  };
  std::vector<Timing> timings;
#endif
  size_t count = 0;
  bool failed = false;
  std::thread receiver([&]() {
    try {
      rclcpp::SerializedMessage data;
      while (rclcpp::ok()) {
        uint32_t header;
        if (!read_exact(&header, sizeof(header), true)) {
          // The supervisor stops both workers together. An early worker exit is
          // detected by the supervisor even when the peer closes between frames.
          if (rclcpp::ok()) rclcpp::shutdown();
          break;
        }
        const size_t size = ntohl(header);
        if (!size || size > 64U * 1024 * 1024)
          throw std::runtime_error("invalid gateway frame length");
        if (data.capacity() < size) data.reserve(size);
        auto & bytes = data.get_rcl_serialized_message();
        read_exact(bytes.buffer, size);
        bytes.buffer_length = size;
#ifdef TRACE_SCAN
        auto received = now_ns();
#endif
        pub->publish(data);
#ifdef TRACE_SCAN
        auto published = now_ns();
        uint32_t stamp[2];
        if (size < 12) throw std::runtime_error("missing fixture timestamp");
        std::memcpy(stamp, bytes.buffer + 4, sizeof(stamp));
        timings.push_back({stamp[0] * INT64_C(1000000000) + stamp[1], received, published});
#endif
        ++count;
      }
    } catch (const std::exception & e) {
      if (rclcpp::ok()) {
        std::cerr << e.what() << std::endl;
        failed = true;
        rclcpp::shutdown();
      }
    }
  });
  rclcpp::spin(node);
  shutdown(STDIN_FILENO, SHUT_RDWR);
  receiver.join();
  std::cout << "cpp destination samples=" << count << std::endl;
#ifdef TRACE_SCAN
  for (auto t : timings) {
    std::cout << "trace destination " << t.start << ' ' << t.received << ' ' << t.published << '\n';
  }
#endif
  return failed ? 1 : 0;
}
