// Lyrical negotiation probe. The adapter understands CPU and the old
// PointCloud2 fixture. The subscription never names that backend.
#include "host_cloud_view.hpp"

#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>

#include <chrono>
#include <fstream>
#include <iostream>
#include <thread>

using Cloud = sensor_msgs::msg::PointCloud2;
using Bytes = std::vector<uint8_t>;
using namespace std::chrono_literals;

void require(bool ok, const char * why)
{
  if (!ok) throw std::runtime_error(why);
}

void run(const std::string & mode, bool expect_shared)
{
  auto node = std::make_shared<rclcpp::Node>("negotiation_reader");
  rclcpp::SubscriptionOptions options;
  if (mode != "default") options.acceptable_buffer_backends = "any";

  Cloud::ConstSharedPtr held;
  bool callback = false;
  auto receive = [&](Cloud::ConstSharedPtr msg) {
    callback = true;
    held = std::move(msg);
  };
  auto subscribe = [&] {
    if (mode == "shared_mutable") {
      return node->create_subscription<Cloud>(
        "/cow", 4, [&](Cloud::SharedPtr msg) {
          callback = true;
          held = std::move(msg);
        }, options);
    }
    if (mode == "unique") {
      return node->create_subscription<Cloud>(
        "/cow", 4, [&](Cloud::UniquePtr msg) {
          callback = true;
          held = std::move(msg);
        }, options);
    }
    return node->create_subscription<Cloud>("/cow", 4, receive, options);
  };
  auto sub = subscribe();
  auto until = std::chrono::steady_clock::now() + 8s;
  if (mode == "manual") {
    auto out = std::make_shared<Cloud>();
    rclcpp::MessageInfo info;
    while (!sub->take(*out, info)) {
      require(std::chrono::steady_clock::now() < until, "take timeout");
      std::this_thread::sleep_for(5ms);
    }
    require(!callback, "manual take unexpectedly invoked callback");
    held = out;
  } else {
    rclcpp::executors::SingleThreadedExecutor exec;
    exec.add_node(node);
    while (!held) {
      require(std::chrono::steady_clock::now() < until, "callback timeout");
      exec.spin_once(100ms);
    }
    exec.remove_node(node);
  }
  sub.reset();
  const auto & data = held->data;
  const auto * view = dynamic_cast<const rmw_agnocast::HostCloudView *>(data.get_impl());
  const auto & bytes = view ? view->bytes() : static_cast<const Bytes &>(data);
  require(bytes.size() == 1048576 && bytes.front() == 71 && bytes.back() == 42, "payload");
  uintptr_t address{};
  require(bool(std::ifstream("address") >> address), "no publisher address");
  bool shared = reinterpret_cast<uintptr_t>(bytes.data()) == address;
  bool ordinary_access = false;
  try {
    ordinary_access = data.data() == bytes.data();
  } catch (const std::runtime_error &) {
    if (!view) throw;
  }
  std::cout << mode << " backend=" << data.get_backend_type() << " shared=" << shared
            << " ordinary_access=" << ordinary_access << std::endl;
  require(shared == expect_shared && bool(view) == shared, "unexpected delivery");
  require(ordinary_access == !shared, "unexpected Buffer accessor behavior");
  Cloud copy = *held;
  require(copy.data.get_backend_type() == "cpu", "copy not owned");
  const auto * saved = std::as_const(copy).data.data();
  copy.data[0] = 9;
  require(saved == copy.data.data() && saved[0] == 9 && bytes.front() == 71, "private edit");
  auto owner = view ? view->owner() : std::weak_ptr<const Bytes>{};
  if (view) require(!owner.expired(), "loan lost after reader destruction");
  held.reset();
  require(owner.expired(), "retained view leaked");
  std::ofstream("done").put('1');
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  rclcpp::init(argc, argv);
  try {
    run(argv[1], std::string(argv[2]) == "shared");
  } catch (const std::exception & e) {
    std::cerr << e.what() << std::endl;
    rclcpp::shutdown();
    return 2;
  }
  rclcpp::shutdown();
}
