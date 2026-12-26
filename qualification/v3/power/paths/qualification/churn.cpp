#include <rclcpp/rclcpp.hpp>
#include <atomic>
#include <chrono>
#include <future>
#include <iostream>
#include <thread>

using namespace std::chrono_literals;

struct Signal
{
  std::promise<void> entered;
  std::atomic<bool> seen{false};
};

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  rclcpp::init(argc, argv);
  std::unique_ptr<rclcpp::Executor> exec;
  if (std::string(argv[1]) == "single") {
    exec = std::make_unique<rclcpp::executors::SingleThreadedExecutor>();
  } else {
    exec = std::make_unique<rclcpp::executors::MultiThreadedExecutor>(
      rclcpp::ExecutorOptions{}, 2);
  }
  rclcpp::NodeOptions opts;
  opts.enable_rosout(false).start_parameter_services(false).start_parameter_event_publisher(false);
  auto spinning = std::async(std::launch::async, [&] {exec->spin();});
  for (int i = 0; i < 20; ++i) {
    auto node = std::make_shared<rclcpp::Node>("churn_" + std::to_string(i), opts);
    exec->add_node(node);
    auto signal = std::make_shared<Signal>();
    auto entered = signal->entered.get_future();
    auto timer = node->create_wall_timer(1ms, [signal] {
      if (!signal->seen.exchange(true)) signal->entered.set_value();
    });
    if (entered.wait_for(3s) != std::future_status::ready) {
      std::cerr << "missing timer " << i << std::endl;
      exec->cancel();
      return 2;
    }
    timer->cancel();
    exec->remove_node(node);
  }
  auto last = std::make_shared<rclcpp::Node>("last", opts);
  exec->add_node(last);
  std::promise<void> gate;
  auto release = gate.get_future().share();
  auto signal = std::make_shared<Signal>();
  auto entered = signal->entered.get_future();
  const bool active = std::string(argv[2]) == "active";
  auto timer = last->create_wall_timer(1ms, [signal, release, active] {
    if (!signal->seen.exchange(true)) {
      signal->entered.set_value();
      if (active && release.wait_for(4s) != std::future_status::ready) {
        throw std::runtime_error("shutdown blocked on callback");
      }
    }
  });
  if (entered.wait_for(3s) != std::future_status::ready) {
    exec->cancel();
    return 3;
  }
  if (!active) {
    timer->cancel();
    std::this_thread::sleep_for(5ms);
  }
  rclcpp::shutdown();
  gate.set_value();
  if (spinning.wait_for(3s) != std::future_status::ready) {
    std::cerr << "missed shutdown" << std::endl;
    exec->cancel();
    return 4;
  }
  spinning.get();
}
