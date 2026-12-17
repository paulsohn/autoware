#include <rclcpp/rclcpp.hpp>
#include <std_srvs/srv/set_bool.hpp>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>

using namespace std::chrono_literals;
using Service = std_srvs::srv::SetBool;

void require(bool ok, const char * what)
{
  if (ok) return;
  std::cerr << what << " " << rmw_get_error_string().str << std::endl;
  std::_Exit(2);
}

struct Pair
{
  rmw_node_t * node;
  rmw_service_t * server;
  rmw_client_t * client;
  std::promise<void> request_sent, response_sent, server_gone, client_gone;
  int64_t sequence{};
  bool value{};
  bool external{}, wait_for_reply{};
  std::promise<void> received;

  static void request(const void * data, size_t)
  {
    auto & p = *static_cast<Pair *>(const_cast<void *>(data));
    p.request_sent.get_future().wait();
    Service::Request req;
    rmw_service_info_t info{};
    bool taken{};
    require(rmw_take_request(p.server, &info, &req, &taken) == 0 && taken &&
      info.request_id.sequence_number == p.sequence && req.data == p.value, "request");
    Service::Response reply;
    reply.success = req.data;
    reply.message = "confirmed";
    require(rmw_send_response(p.server, &info.request_id, &reply) == 0, "send response");
    p.response_sent.set_value();
    if (p.wait_for_reply) p.received.get_future().wait();
    if (!p.external) require(rmw_destroy_service(p.node, p.server) == 0, "destroy server");
    p.server_gone.set_value();
  }

  static void response(const void * data, size_t)
  {
    auto & p = *static_cast<Pair *>(const_cast<void *>(data));
    p.response_sent.get_future().wait();
    Service::Response reply;
    rmw_service_info_t info{};
    bool taken{};
    require(rmw_take_response(p.client, &info, &reply, &taken) == 0 && taken &&
      info.request_id.sequence_number == p.sequence && reply.success == p.value &&
      reply.message == "confirmed", "response");
    p.received.set_value();
    if (!p.external) require(rmw_destroy_client(p.node, p.client) == 0, "destroy client");
    p.client_gone.set_value();
  }
};

int main(int argc, char ** argv)
{
  if (argc != 2) return 1;
  std::string mode = argv[1];
  rclcpp::init(argc, argv);
  auto base = rclcpp::contexts::get_global_default_context()->get_rcl_context();
  auto * owner = rcl_context_get_rmw_context(base.get());
  std::string arm = std::getenv("REPLY_ARM") ? std::getenv("REPLY_ARM") : "candidate";
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  for (std::string lib : {"rcl/lib/librcl.so", "rclcpp/lib/librclcpp.so",
      "rmw_agnocast/lib/librmw_agnocast.so", "agnocastlib/lib/libagnocast.so"})
    require(paths.find("/work/" + (lib.find("rmw_") == 0 ? arm : "candidate") + "/install/" + lib) != paths.npos, lib.c_str());
  maps.close();
  auto count = [](const char * path) {
    using Iter = std::filesystem::directory_iterator;
    return std::distance(Iter(path), Iter{});
  };
  auto ts = rosidl_typesupport_cpp::get_service_type_support_handle<Service>();
  auto qos = rmw_qos_profile_services_default;
  const char * name = "/retire_rpc";
  long tasks{}, fds{};
  for (unsigned i = 0; i <= 100; ++i) {
    rmw_context_t ctx{};
    require(rmw_init(&owner->options, &ctx) == 0, "init");
    auto * node = rmw_create_node(&ctx, "rpc_reader", "/");
    require(node, "node");
    Pair p{node, rmw_create_service(node, ts, name, &qos), rmw_create_client(node, ts, name, &qos)};
    p.external = mode.find("external") == 0;
    p.wait_for_reply = mode.find("ack") != mode.npos;
    require(p.server && p.client, "endpoints");
    require(rmw_service_set_on_new_request_callback(p.server, Pair::request, &p) == 0, "register request");
    require(rmw_client_set_on_new_response_callback(p.client, Pair::response, &p) == 0, "register response");
    Service::Request req;
    req.data = p.value = i % 2;
    require(rmw_send_request(p.client, &req, &p.sequence) == 0, "send");
    p.request_sent.set_value();
    require(p.server_gone.get_future().wait_for(2s) == std::future_status::ready, "server timeout");
    if (p.external) require(rmw_destroy_service(node, p.server) == 0, "external server");
    if (p.client_gone.get_future().wait_for(1s) != std::future_status::ready) {
      std::cerr << mode << " missing response trial=" << i << std::endl;
      std::_Exit(4);
    }
    if (p.external) require(rmw_destroy_client(node, p.client) == 0, "external client");
    require(rmw_destroy_node(node) == 0 && rmw_shutdown(&ctx) == 0 &&
      rmw_context_fini(&ctx) == 0, "context cleanup");
    if (!i) {
      std::this_thread::sleep_for(50ms);
      tasks = count("/proc/self/task");
      fds = count("/proc/self/fd");
    }
    auto end = std::chrono::steady_clock::now() + 2s;
    while (count("/proc/self/task") != tasks || count("/proc/self/fd") != fds) {
      require(std::chrono::steady_clock::now() < end, "residual resources");
      std::this_thread::sleep_for(1ms);
    }
  }
  std::cout << "PASS " << mode << " warmup=1 requests=100 replies=100 stable_tasks_and_fds=1\n";
  rclcpp::shutdown();
}
