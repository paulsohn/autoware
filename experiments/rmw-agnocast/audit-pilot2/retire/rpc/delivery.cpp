#include <rclcpp/rclcpp.hpp>
#include <std_srvs/srv/set_bool.hpp>
#include <filesystem>
#include <fstream>
#include <iostream>
using namespace std::chrono_literals;
using Service = std_srvs::srv::SetBool;

void wait_file(const char * name)
{
  auto deadline = std::chrono::steady_clock::now() + 5s;
  while (!std::filesystem::exists(name)) {
    if (std::chrono::steady_clock::now() > deadline) std::_Exit(5);
    std::this_thread::sleep_for(1ms);
  }
}
void mark(const char * name) { std::ofstream(name) << "ok"; }

int main(int argc, char ** argv)
{
  if (argc != 3) return 1;
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>(argv[1]);
  std::string arm = std::getenv("REPLY_ARM") ? std::getenv("REPLY_ARM") : "candidate";
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
      "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"})
    if (paths.find("/work/" + (lib.find("rmw_") == 0 ? arm : "candidate") + "/install/" + lib) == paths.npos) return 6;
  std::string mode = argv[2];
  const char * name = "/delivery";
  if (std::string(argv[1]) == "sender") {
    auto server = node->create_service<Service>(name,
      [](std::shared_ptr<Service::Request> req, std::shared_ptr<Service::Response> reply) {
        mark("request");
        wait_file("send");
        reply->success = req->data;
        reply->message = "verified";
      });
    rclcpp::executors::SingleThreadedExecutor executor;
    executor.add_node(node);
    while (!std::filesystem::exists("request")) executor.spin_once(100ms);
    mark("sent");
    if (mode == "delayed") std::this_thread::sleep_for(200ms);
    if (mode == "admitted") wait_file("notification");
    if (mode == "retained") wait_file("taken");
    server.reset();
    mark("removed");
    if (mode != "exit") wait_file("done");
  } else {
    auto client = node->create_client<Service>(name);
    if (!client->wait_for_service(3s)) return 2;
    client->set_on_new_response_callback([](size_t) { mark("notification"); });
    auto req = std::make_shared<Service::Request>();
    req->data = true;
    auto result = client->async_send_request(req);
    if (mode != "retained") wait_file("removed");
    if (rclcpp::spin_until_future_complete(node, result, 500ms) !=
        rclcpp::FutureReturnCode::SUCCESS) return 4;
    auto reply = result.get();
    if (!reply->success || reply->message != "verified") return 3;
    mark("taken");
  }
  rclcpp::shutdown();
}
