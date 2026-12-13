#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>

#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Cloud = sensor_msgs::msg::PointCloud2;
using Bytes = std::vector<uint8_t>;
namespace fs = std::filesystem;

void require(bool ok, const char * why)
{
  if (!ok) throw std::runtime_error(why);
}

void run(const std::string & role, const std::string & mode)
{
  auto node = std::make_shared<rclcpp::Node>("cow_" + role);
  auto deadline = std::chrono::steady_clock::now() + 8s;
  if (role == "writer") {
    auto pub = node->create_publisher<Cloud>("/cow", 4);
    while (pub->get_subscription_count() != 1) {
      require(std::chrono::steady_clock::now() < deadline, "reader missing");
      std::this_thread::sleep_for(5ms);
    }
    Cloud sample;
    sample.height = sample.point_step = 1;
    sample.width = sample.row_step = 1024 * 1024;
    sample.data.resize(sample.width);
    sample.data[0] = 71;
    sample.data.back() = 42;
    pub->publish(sample);
    while (rclcpp::ok() && !fs::exists("done")) {
      require(std::chrono::steady_clock::now() < deadline, "no reader acknowledgement");
      std::this_thread::sleep_for(5ms);
    }
    return;
  }

  Cloud::ConstSharedPtr held;
  auto receive = [&](Cloud::ConstSharedPtr msg) { held = msg; };
  auto subscribe = [&] {
    if (mode == "explicit") {
      rclcpp::SubscriptionOptions request;
      request.acceptable_buffer_backends = "borrowed_cpu";
      return node->create_subscription<Cloud>("/cow", 4, receive, request);
    }
    return node->create_subscription<Cloud>("/cow", 4, receive);
  };
  auto sub = subscribe();
  rclcpp::executors::SingleThreadedExecutor exec;
  exec.add_node(node);
  while (!held) {
    require(std::chrono::steady_clock::now() < deadline, "no callback");
    exec.spin_once(100ms);
  }
  exec.remove_node(node);
  sub.reset();
  uintptr_t address = 0;
  require(bool(std::ifstream("address") >> address), "missing publisher address");
  const auto & data = held->data;
  const auto * before = data.data();
  const bool shared = reinterpret_cast<uintptr_t>(before) == address;
  require(shared == (mode != "copy"), "unexpected wire address");
  require(data.size() == 1048576 && data[0] == 71 && data.at(0) == 71 &&
          data.back() == 42 && data.begin() == data.cbegin() && *data.rbegin() == 42 &&
          static_cast<const Bytes &>(data).data() == before, "const access");
  std::cout << mode << " readable shared=" << shared << std::endl;

  // This uses the installed generated serializer, compiled with the original headers.
  if (mode == "serialize" || mode == "explicit") {
    rclcpp::Serialization<Cloud> codec;
    rclcpp::SerializedMessage bytes;
    codec.serialize_message(held.get(), &bytes);
    Cloud result;
    codec.deserialize_message(&bytes, &result);
    require(result == *held, "serialized round trip");
  }

  // Forward through the RMW into a subscriber explicitly requesting owned CPU data.
  auto forward = node->create_publisher<Cloud>("/forward", 4);
  rclcpp::SubscriptionOptions options;
  options.acceptable_buffer_backends = "cpu";
  auto owned = node->create_subscription<Cloud>("/forward", 4, [](Cloud::ConstSharedPtr) {}, options);
  forward->publish(*held);
  Cloud forwarded;
  rclcpp::MessageInfo info;
  while (!owned->take(forwarded, info)) {
    require(std::chrono::steady_clock::now() < deadline, "forwarding timeout");
    std::this_thread::sleep_for(5ms);
  }
  require(forwarded.data.get_backend_type() == "cpu" && forwarded == *held, "CPU fallback");
  auto local = *held;
  if (shared) require(std::as_const(local).data.data() == before, "copy detached on read");
  auto * writable = local.data.data();
  require(writable != before, "mutable pointer still shared");
  writable[0] = 9;
  require(data[0] == 71 && local.data.data() == writable && local.data[0] == 9, "mutation leaked");
  auto edits = *held;
  edits.data.insert(edits.data.cbegin() + 1, std::as_const(edits.data).back());
  require(edits.data[1] == 42 && edits.data.size() == data.size() + 1, "insert");
  edits = *held;
  edits.data.erase(edits.data.cbegin(), edits.data.cbegin() + 1);
  require(edits.data.size() + 1 == data.size() && edits.data[0] == 0, "erase");
  edits = *held;
  Bytes & vector = edits.data;
  vector.back() = 77;
  require(data.back() == 42 && data.data() == before, "vector conversion leaked");
  std::cout << "private mutation, insert, erase and vector conversion passed" << std::endl;
  held.reset();
  std::ofstream("done").put('1');
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  rclcpp::init(argc, argv);
  try {
    run(argv[1], argv[2]);
  } catch (const std::exception & e) {
    std::cerr << e.what() << std::endl;
    rclcpp::shutdown();
    return 2;
  }
  rclcpp::shutdown();
}
