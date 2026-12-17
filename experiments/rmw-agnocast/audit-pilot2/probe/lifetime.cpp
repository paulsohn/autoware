#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>

#include <atomic>
#include <filesystem>
#include <future>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;
using Message = std_msgs::msg::UInt64;

void require(bool condition, const char * reason)
{
  if (!condition) throw std::runtime_error(reason);
}

// Race two independent actions. The waiter owns its subscription throughout.
void registration(rclcpp::Node & node)
{
  auto pub = node.create_publisher<Message>("lifetime", 4);
  for (unsigned i = 1; i <= 50; ++i) {
    auto sub = node.create_subscription<Message>("lifetime", 4, [](const Message &) {});
    std::atomic<unsigned> arrivals{0};
    rclcpp::WaitSet set;
    set.add_subscription(sub);
    std::promise<void> entering;
    auto waiting = std::async(std::launch::async, [&] {
      entering.set_value();
      return set.wait(1s).kind();
    });
    entering.get_future().wait();
    if (i % 2) std::this_thread::sleep_for(2ms);
    sub->set_on_new_message_callback([&](size_t n) { arrivals.fetch_add(n); });
    Message message;
    message.data = i;
    pub->publish(message);
    const auto result = waiting.get();
    const auto until = std::chrono::steady_clock::now() + 1s;
    while (!arrivals && std::chrono::steady_clock::now() < until) std::this_thread::sleep_for(1ms);
    sub->clear_on_new_message_callback();
    set.remove_subscription(sub);
    require(result == rclcpp::WaitResultKind::Ready, "wait missed publication");
    require(arrivals == 1, "incorrect notification count");
    rclcpp::MessageInfo info;
    Message received;
    require(sub->take(received, info) && received.data == i, "incorrect take");
    require(!sub->take(received, info), "duplicate take");
  }
}

// The subscription's C handle must outlive the last shared callback argument.
void retain(rclcpp::Node::SharedPtr & node, bool early_shutdown)
{
  std::vector<Message::ConstSharedPtr> held;
  std::vector<std::weak_ptr<rcl_subscription_t>> handles;
  {
    rclcpp::executors::SingleThreadedExecutor exec;
    exec.add_node(node);
    for (unsigned i = 1; i <= 20; ++i) {
      auto sub = node->create_subscription<Message>("lifetime", 1,
        [&](Message::ConstSharedPtr msg) { held.push_back(std::move(msg)); });
      auto pub = node->create_publisher<Message>("lifetime", 1);
      require(pub->can_loan_messages() && sub->can_loan_messages(), "loan unavailable");
      handles.emplace_back(sub->get_subscription_handle());
      auto loan = pub->borrow_loaned_message();
      auto * address = &loan.get();
      address->data = i;
      pub->publish(std::move(loan));
      const auto until = std::chrono::steady_clock::now() + 2s;
      while (held.size() < i && std::chrono::steady_clock::now() < until) exec.spin_once(20ms);
      require(held.size() == i && held.back().get() == address, "no shared delivery");
      pub.reset();
      sub.reset();
    }
    exec.remove_node(node);
  }
  node.reset();
  if (early_shutdown) rclcpp::shutdown();
  for (const auto & handle : handles) require(!handle.expired(), "handle released early");
  auto release = [&](size_t offset) {
    for (size_t i = offset; i < held.size(); i += 2) {
      require(held[i]->data == i + 1, "retained data changed");
      held[i].reset();
    }
  };
  std::thread even(release, 0), odd(release, 1);
  even.join();
  odd.join();
  for (const auto & handle : handles) require(handle.expired(), "subscription still owned");
}

// Keep the node and writer unchanged to isolate what each retained sample pins.
void footprint(rclcpp::Node & node)
{
  std::vector<Message::ConstSharedPtr> held;
  auto pub = node.create_publisher<Message>("lifetime", 1);
  rclcpp::executors::SingleThreadedExecutor exec;
  exec.add_node(node.get_node_base_interface());
  auto report = [&](const char * phase) {
    std::this_thread::sleep_for(50ms);
    auto count = [](const char * dir) {
      using Iter = std::filesystem::directory_iterator;
      return std::distance(Iter(dir), Iter{});
    };
    std::cout << phase << " held=" << held.size() << " matches=" << pub->get_subscription_count()
              << " tasks=" << count("/proc/self/task") << " fds=" << count("/proc/self/fd")
              << std::endl;
  };
  report("before");
  for (size_t i = 1; i <= 20; ++i) {
    auto sub = node.create_subscription<Message>("lifetime", 1,
      [&](Message::ConstSharedPtr msg) { held.push_back(std::move(msg)); });
    std::weak_ptr<rclcpp::Subscription<Message>> weak = sub;
    auto loan = pub->borrow_loaned_message();
    auto * address = &loan.get();
    address->data = i;
    pub->publish(std::move(loan));
    const auto until = std::chrono::steady_clock::now() + 2s;
    while (held.size() < i && std::chrono::steady_clock::now() < until) exec.spin_once(20ms);
    require(held.size() == i && held.back().get() == address, "no shared delivery");
    sub.reset();
    require(weak.expired(), "subscription wrapper still owned");
  }
  report("retained");
  for (size_t i = 0; i < held.size(); ++i) require(held[i]->data == i + 1, "retained data changed");
  held.clear();
  report("released");
  require(pub->get_subscription_count() == 0, "matches persist after release");
  exec.remove_node(node.get_node_base_interface());
}

int main(int argc, char ** argv)
{
  if (argc != 2) return 2;
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("lifetime_probe");
  const std::string mode = argv[1];
  if (mode == "registration") registration(*node);
  else if (mode == "footprint") {
    for (size_t i = 0; i < 3; ++i) footprint(*node);
  }
  else if (mode == "retain" || mode == "shutdown") retain(node, mode == "shutdown");
  else return 2;
  node.reset();
  if (rclcpp::ok()) rclcpp::shutdown();
  std::cout << mode << " passed\n";
}
