#include <rclcpp/rclcpp.hpp>
#include <std_srvs/srv/set_bool.hpp>

#include <algorithm>
#include <iostream>

using namespace std::chrono_literals;
using Service = std_srvs::srv::SetBool;

/// Run a separate server and client with the same service name and reply size.
int main(int argc, char ** argv)
{
  if (argc != 4) return 2;
  rclcpp::init(argc, argv);
  const std::string role = argv[1];
  const std::string payload(std::stoul(argv[3]), 'x');
  auto node = std::make_shared<rclcpp::Node>("timing_" + role);
  if (role == "server") {
    auto server = node->create_service<Service>(
      argv[2], [&](Service::Request::SharedPtr request, Service::Response::SharedPtr response) {
        response->success = request->data;
        response->message = payload;
      });
    rclcpp::spin(node);
  } else {
    auto client = node->create_client<Service>(argv[2]);
    if (!client->wait_for_service(3s)) return role == "isolated" ? 0 : 3;
    if (role == "isolated") return 4;
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(node);
    std::vector<double> samples;
    for (int i = -100; i < 1000; ++i) {
      auto request = std::make_shared<Service::Request>();
      request->data = i % 2 != 0;
      const auto start = std::chrono::steady_clock::now();
      auto future = client->async_send_request(request);
      if (executor.spin_until_future_complete(future, 2s) != rclcpp::FutureReturnCode::SUCCESS)
        return 5;
      auto response = future.get();
      const auto elapsed = std::chrono::steady_clock::now() - start;
      if (response->success != request->data || response->message != payload) return 6;
      if (i >= 0) samples.push_back(std::chrono::duration<double, std::micro>(elapsed).count());
    }
    std::sort(samples.begin(), samples.end());
    std::cout << "bytes=" << payload.size() << " median_us=" << (samples[499] + samples[500]) / 2
              << " p95_us=" << samples[949] << std::endl;
  }
  node.reset();
  rclcpp::shutdown();
}
