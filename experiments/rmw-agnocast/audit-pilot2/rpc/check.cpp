#include <rclcpp/rclcpp.hpp>
#include <std_srvs/srv/set_bool.hpp>

#include <fstream>
#include <iostream>

using Service = std_srvs::srv::SetBool;
using namespace std::chrono_literals;

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  {
    auto node = std::make_shared<rclcpp::Node>("rpc_counts");
    const char * name = "/audit_rpc_counts";
    auto observer = node->create_client<Service>(name);
    std::ifstream maps("/proc/self/maps");
    std::string paths((std::istreambuf_iterator<char>(maps)), {});
    for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
        "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"}) {
      if (paths.find("/work/candidate/install/" + lib) == paths.npos) return 1;
    }
    unsigned replies = 0;
    for (unsigned i = 0; i < 100; ++i) {
      if (observer->service_is_ready()) return 2;
      auto server = node->create_service<Service>(
        name, [](std::shared_ptr<Service::Request> req, std::shared_ptr<Service::Response> res) {
          res->success = req->data;
          res->message = req->data ? "first" : "second";
        });
      if (!observer->service_is_ready()) return 3;
      // The second reply triggers pruning of the first client's reply route.
      for (bool value : {true, false}) {
        auto client = node->create_client<Service>(name);
        if (!client->service_is_ready()) return 4;
        auto req = std::make_shared<Service::Request>();
        req->data = value;
        auto future = client->async_send_request(req);
        if (rclcpp::spin_until_future_complete(node, future, 2s) !=
            rclcpp::FutureReturnCode::SUCCESS) return 5;
        auto res = future.get();
        if (res->success != value || res->message != (value ? "first" : "second")) return 6;
        ++replies;
      }
      server.reset();
      if (observer->service_is_ready()) return 7;
    }
    std::cout << "PASS servers=100 temporary_clients=200 replies=" << replies << std::endl;
  }
  rclcpp::shutdown();
}
