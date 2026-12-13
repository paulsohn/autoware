#include <rclcpp/rclcpp.hpp>

#include <std_srvs/srv/set_bool.hpp>

#include <filesystem>
#include <fstream>
#include <iostream>
using namespace std::chrono_literals;
int main(int argc, char ** argv)
{
  if (argc != 3) return 2;
  rclcpp::init(argc, argv);
  std::string role = argv[1];
  auto node = std::make_shared<rclcpp::Node>("api_" + role);
  using Service = std_srvs::srv::SetBool;
  if (role == "server") {
    auto server = node->create_service<Service>(
      argv[2],
      [](std::shared_ptr<Service::Request> request, std::shared_ptr<Service::Response> response) {
        response->success = request->data;
        response->message = request->data ? "true client" : "false client";
      });
    rclcpp::spin(node);
  } else {
    auto client = node->create_client<Service>(argv[2]);
    auto until = std::chrono::steady_clock::now() + 5s;
    auto ready = [&] {
      if (!client->service_is_ready() || node->count_services(argv[2]) != 1 ||
          node->count_clients(argv[2]) != 2 ||
          node->get_servers_info_by_service(argv[2]).size() != 1 ||
          node->get_clients_info_by_service(argv[2]).size() != 2)
        return false;
      const auto services = node->get_service_names_and_types_by_node("api_server", "/");
      auto service = services.find(argv[2]);
      return service != services.end() && service->second.size() == 1 &&
             service->second.front() == "std_srvs/srv/SetBool";
    };
    while (!ready()) {
      if (std::chrono::steady_clock::now() >= until) {
        std::cerr << role << " expected one server and two clients, saw "
                  << node->count_services(argv[2]) << " and " << node->count_clients(argv[2])
                  << std::endl;
        return 6;
      }
      std::this_thread::sleep_for(10ms);
    }
    // Neither client may finish before its peer has checked the same live graph.
    std::ofstream(role).put('1');
    while (!std::filesystem::exists(role == "first" ? "second" : "first")) {
      if (std::chrono::steady_clock::now() >= until) return 3;
      std::this_thread::sleep_for(1ms);
    }
    auto req = std::make_shared<Service::Request>();
    req->data = role == "first";
    auto future = client->async_send_request(req);
    if (rclcpp::spin_until_future_complete(node, future, 5s) != rclcpp::FutureReturnCode::SUCCESS)
      return 4;
    auto res = future.get();
    std::cout << role << " received " << res->message << std::endl;
    if (res->success != req->data || res->message != (req->data ? "true client" : "false client"))
      return 5;
  }
  node.reset();
  rclcpp::shutdown();
  return 0;
}
