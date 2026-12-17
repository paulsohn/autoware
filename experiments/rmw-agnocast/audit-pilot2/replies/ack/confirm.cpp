#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/u_int64.hpp>
#include <std_srvs/srv/set_bool.hpp>
#include <filesystem>
#include <fstream>
#include <random>

using namespace std::chrono_literals;
using Service = std_srvs::srv::SetBool;
using Receipt = std_msgs::msg::UInt64;

void mark(const char * name) { std::ofstream(name) << "ok"; }
void wait_file(const char * name)
{
  auto end = std::chrono::steady_clock::now() + 5s;
  while (!std::filesystem::exists(name)) {
    if (std::chrono::steady_clock::now() > end) std::_Exit(5);
    std::this_thread::sleep_for(1ms);
  }
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>(argv[1]);
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
      "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"})
    if (paths.find("/work/candidate/install/" + lib) == paths.npos) return 6;
  std::string mode = argv[2];
  if (std::string(argv[1]) == "sender") {
    const auto token = std::mt19937_64(std::random_device{}())();
    bool confirmed = false;
    auto receipts = node->create_subscription<Receipt>("/receipt", 10,
      [&](const Receipt & receipt) {
        if (receipt.data == token) confirmed = true;
        else mark("ignored");
      });
    auto server = node->create_service<Service>("/delivery",
      [&](std::shared_ptr<Service::Request> req, std::shared_ptr<Service::Response> reply) {
        mark("request");
        wait_file("send");
        reply->success = req->data;
        reply->message = std::to_string(token);
      });
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(node);
    while (!std::filesystem::exists("request")) executor.spin_once(100ms);
    mark("sent");
    const auto end = std::chrono::steady_clock::now() + 1500ms;
    while (!confirmed && std::chrono::steady_clock::now() < end) executor.spin_once(10ms);
    server.reset();
    mark(confirmed ? "confirmed" : "unknown");
  } else {
    auto receipts = node->create_publisher<Receipt>("/receipt", 10);
    auto client = node->create_client<Service>("/delivery");
    if (!client->wait_for_service(3s)) return 2;
    auto req = std::make_shared<Service::Request>();
    req->data = true;
    auto result = client->async_send_request(req);
    if (rclcpp::spin_until_future_complete(node, result, 3s) !=
        rclcpp::FutureReturnCode::SUCCESS) return 4;
    auto reply = result.get();
    if (!reply->success) return 3;
    mark("taken");
    Receipt receipt;
    receipt.data = std::stoull(reply->message);
    if (mode == "wrong") ++receipt.data;
    receipts->publish(receipt);
    // Keep the confirmation writer alive while the server can still receive it.
    auto end = std::chrono::steady_clock::now() + 3s;
    while (client->service_is_ready()) {
      if (std::chrono::steady_clock::now() > end) return 7;
      std::this_thread::sleep_for(5ms);
    }
  }
  rclcpp::shutdown();
}
