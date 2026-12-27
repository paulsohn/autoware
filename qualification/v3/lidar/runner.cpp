// Test-only static component container. Changing process placement leaves the
// crop and synchronization executor assignments unchanged.
#include <agnocast_buffer/agnocast_buffer.hpp>
#include <class_loader/class_loader.hpp>
#include <rclcpp_components/node_factory.hpp>
#ifdef SYNC_NATIVE
#include <agnocast/node/agnocast_only_single_threaded_executor.hpp>
#include <autoware/agnocast_wrapper/node.hpp>
#else
#include <callback_isolated_executor/callback_isolated_executor.hpp>
#endif
#include <csignal>
#include <dlfcn.h>
#include <sys/resource.h>

volatile std::sig_atomic_t interrupted{};
void wait_finished();
using PayloadAddresses = std::array<uintptr_t, 256>;
PayloadAddresses published{}, received{};
int n_sent{}, n_received{};
#include "fixture.hpp"

using namespace std::chrono_literals;
namespace fs = std::filesystem;
const bool ipc = std::getenv("USE_IPC");
const bool road = std::getenv("ROAD_PROCESS");
const fs::path done = fs::path(std::getenv("PIPELINE_DIR")) / "verified";

void wait_finished()
{
  const auto limit = Clock::now() + 60s;
  while (!interrupted && rclcpp::ok() && !fs::exists(done)) {
    check(Clock::now() < limit, "verification timeout");
    std::this_thread::sleep_for(50ms);
  }
}

// The same node options can yield different routes. Count actual publications
// crossing rcl, including loaned output. Never decode middleware-owned payloads.
static std::atomic<int> raw{}, cropped{}, output{}, loaned{};
static void count_publish(const rcl_publisher_t * p, bool loan)
{
  const std::string_view topic(rcl_publisher_get_topic_name(p));
  if (topic.starts_with("/raw/")) ++raw;
  if (topic.starts_with("/sync/")) ++cropped;
  if (topic == "/output") {
    ++output;
    if (loan) ++loaned;
  }
}

// Diagnostics only. Only the named fixture topics carry PointCloud2.
extern "C" rcl_ret_t rcl_take(
  const rcl_subscription_t * sub, void * data, rmw_message_info_t * info,
  rmw_subscription_allocation_t * allocation)
{
  static auto next = reinterpret_cast<decltype(&rcl_take)>(dlsym(RTLD_NEXT, "rcl_take"));
  const auto result = next(sub, data, info, allocation);
  if (result == RCL_RET_OK && lidar_trace::enabled()) {
    const std::string_view topic(rcl_subscription_get_topic_name(sub));
    if (topic.starts_with("/raw/sync/") || topic.starts_with("/sync/") || topic == "/output") {
      const auto stamp = rclcpp::Time(static_cast<Cloud *>(data)->header.stamp).nanoseconds();
      lidar_trace::mark(topic == "/output" ? "sink_taken" :
                        topic.starts_with("/raw/") ? "crop_taken" : "sync_taken", stamp);
    }
  }
  return result;
}

extern "C" rcl_ret_t rcl_publish(
  const rcl_publisher_t * p, const void * data, rmw_publisher_allocation_t * allocation)
{
  static auto next = reinterpret_cast<decltype(&rcl_publish)>(dlsym(RTLD_NEXT, "rcl_publish"));
  count_publish(p, false);
  if (lidar_trace::enabled() && std::string_view(rcl_publisher_get_topic_name(p)).starts_with("/sync/")) {
    lidar_trace::mark("crop_publish", rclcpp::Time(static_cast<const Cloud *>(data)->header.stamp).nanoseconds());
  }
  return next(p, data, allocation);
}

extern "C" rcl_ret_t rcl_publish_loaned_message(
  const rcl_publisher_t * p, void * data, rmw_publisher_allocation_t * allocation)
{
  static auto next = reinterpret_cast<decltype(&rcl_publish_loaned_message)>(
    dlsym(RTLD_NEXT, "rcl_publish_loaned_message"));
  count_publish(p, true);
  if (std::string_view(rcl_publisher_get_topic_name(p)) == "/output") {
    const auto & cloud = *static_cast<const Cloud *>(data);
    const auto & bytes = static_cast<const std::vector<uint8_t> &>(cloud.data);
    published.at(n_sent++) = reinterpret_cast<uintptr_t>(bytes.data());
  }
  return next(p, data, allocation);
}

rclcpp::NodeOptions options(std::vector<std::string> args = {})
{
  return rclcpp::NodeOptions{}.use_intra_process_comms(ipc).arguments(args);
}

using Instance = rclcpp_components::NodeInstanceWrapper;
struct Component
{
  class_loader::ClassLoader loader;
  std::shared_ptr<rclcpp_components::NodeFactory> factory;
  std::vector<Instance> instances;

  Component(std::string lib, std::string name) : loader("libuniverse_" + lib + ".so")
  {
    factory = loader.createInstance<rclcpp_components::NodeFactory>(
      "rclcpp_components::NodeFactoryTemplate<autoware::pointcloud_preprocessor::" + name + ">");
  }

  Instance & add(std::vector<std::string> args)
  {
    instances.push_back(factory->create_node_instance(options(args)));
    auto & instance = instances.back();
#ifndef SYNC_NATIVE
    check(instance.get_node_base_interface()->get_use_intra_process_default() == ipc,
          "component ignored IPC option");
#endif
    return instance;
  }
};

const std::string config = "/ws/install/universe_sync_benchmark/share/universe_sync_benchmark/config/";
void graph(const std::string & role)
{
  const bool crop = role == "crop" || role == "process" || role == "all";
  const bool sync = role == "sync" || role == "process" || role == "all";
  std::unique_ptr<Component> crops, synchronizer;
#ifdef SYNC_NATIVE
  using CropExecutor = agnocast::AgnocastOnlySingleThreadedExecutor;
  using SyncExecutor = native_sync::Executor;
#else
  using CropExecutor = rclcpp::executors::SingleThreadedExecutor;
  using SyncExecutor = CallbackIsolatedExecutor;
#endif
  std::unique_ptr<CropExecutor> ce;
  std::unique_ptr<rclcpp::Executor> se;
  std::thread tc, ts, publisher;
  if (crop) {
    crops = std::make_unique<Component>("crop", "CropBoxFilterComponent");
    ce = std::make_unique<CropExecutor>();
    for (int i = 0; i < 3; ++i) {
      auto frame = std::string(road || !i ? "base_link" : "sync_lidar");
      auto name = topics[i].substr(6);
      const auto low = road ? -40.0 : i * 8192 - 0.5;
      const auto high = road ? 65.0 : i * 8192 + 16383.5;
      auto & node = crops->add({
        "--ros-args", "-r", "__node:=crop_" + name,
        "-r", "input:=/raw/" + (road ? name : "sync/" + name), "-r", "output:=" + topics[i],
        "--params-file", config + "crop_box_filter_node.param.yaml",
        "-p", "input_frame:=" + frame, "-p", "output_frame:=" + frame,
        "-p", "min_x:=" + std::to_string(low), "-p", "max_x:=" + std::to_string(high),
        "-p", road ? "min_y:=-30.0" : "min_y:=-1.0", "-p", road ? "max_y:=30.0" : "max_y:=24.0",
        "-p", road ? "min_z:=-2.0" : "min_z:=-1.0", "-p", road ? "max_z:=5.0" : "max_z:=3.0"});
#ifdef SYNC_NATIVE
      auto wrapper = std::static_pointer_cast<autoware::agnocast_wrapper::Node>(node.get_node_instance());
      ce->add_node(wrapper->get_agnocast_node());
#else
      ce->add_node(node.get_node_base_interface());
#endif
    }
    tc = std::thread([&] { ce->spin(); });
  }
  if (sync) {
    synchronizer = std::make_unique<Component>("sync", "PointCloudConcatenateDataSynchronizerComponent");
    auto & node = synchronizer->add({
      "--ros-args", "--params-file", config + "concatenate_and_time_sync_node.param.yaml",
      "-p", "input_topics:=[/sync/left, /sync/right, /sync/top]",
      "-p", "is_motion_compensated:=false", "-p", "publish_synchronized_pointcloud:=false",
      "-p", road ? "timeout_sec:=0.08" : "timeout_sec:=0.04"});
    if (std::getenv("SINGLE_SYNC")) se = std::make_unique<rclcpp::executors::SingleThreadedExecutor>();
    else se = std::make_unique<SyncExecutor>();
    se->add_node(node.get_node_base_interface());
    ts = std::thread([&] { se->spin(); });
  }
  if (role == "source" || role == "all") {
    publisher = std::thread([] {
      pipeline_source(std::make_shared<rclcpp::Node>("pipeline_source", options()), done.parent_path());
    });
  }
  if (role == "sink" || role == "all") {
    sink(std::make_shared<rclcpp::Node>("pipeline_sink", options()));
    std::ofstream(done) << "ok";
  } else {
    wait_finished();
  }
  if (publisher.joinable()) publisher.join();
  if (crop) { ce->cancel(); tc.join(); }
  if (sync) {
#ifdef SYNC_NATIVE
    se->cancel();
#else
    // Standalone CIE runs independent executors. Close their common context.
    rclcpp::shutdown();
#endif
    ts.join();
  }
}

int main(int argc, char ** argv)
{
  const std::string role = argv[1];
  const bool crop = role == "crop" || role == "process" || role == "all";
  rclcpp::InitOptions init;
#ifdef SYNC_NATIVE
  if (crop) init.auto_initialize_logging(false);  // The Agnocast context owns rcl logging.
#endif
  rclcpp::init(1, argv, init);
#ifdef SYNC_NATIVE
  if (crop) autoware::agnocast_wrapper::init(1, argv, true);
#endif
  if (road) {
    std::signal(SIGINT, [](int) { interrupted = 1; });
    std::signal(SIGTERM, [](int) { interrupted = 1; });
  }
  // A normal component container constructs its management node before loading
  // any TF singletons. Keep that lifetime order for the frozen rclcpp overlay.
  if (crop) {
    auto manager = std::make_shared<rclcpp::Node>(
      "matrix_container", rclcpp::NodeOptions().start_parameter_services(false)
      .start_parameter_event_publisher(false).enable_rosout(false));
    graph(role);
  } else {
    graph(role);
  }
#ifdef SYNC_NATIVE
  if (crop) autoware::agnocast_wrapper::shutdown();
#endif
  rclcpp::shutdown();
  if (std::getenv("SYNC_LOAN_OUTPUT")) {
    if (n_sent) {
      std::ofstream log(done.parent_path() / "published");
      for (int i = 0; i < n_sent; ++i) log << published[i] << '\n';
    }
    if (n_received) {
      std::ofstream log(done.parent_path() / "received");
      for (int i = 0; i < n_received; ++i) log << received[i] << '\n';
    }
  }
  rusage usage{};
  getrusage(RUSAGE_SELF, &usage);
  std::fprintf(stderr, "routes raw=%d crop=%d out=%d loan=%d ipc=%d minor=%ld major=%ld rss=%ld\n",
    raw.load(), cropped.load(), output.load(), loaned.load(), int(ipc),
    usage.ru_minflt, usage.ru_majflt, usage.ru_maxrss);
}
