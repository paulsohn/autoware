#include <class_loader/class_loader.hpp>
#include <rclcpp_components/node_factory.hpp>
#include <rclcpp/rclcpp.hpp>
#include <atomic>
#include <iostream>
#include <thread>
#ifdef NATIVE
#include <agnocast/node/agnocast_only_callback_isolated_executor.hpp>
#include <agnocast/agnocast_callback_isolated_executor.hpp>
#include <autoware/agnocast_wrapper/node.hpp>
namespace wrapper = autoware::agnocast_wrapper;
#else
#include <callback_isolated_executor/callback_isolated_executor.hpp>
#endif

// Count dispatch, not just the publisher option. The probe owns the tracepoint in this executable.
static std::atomic<unsigned> local{};
extern "C" void ros_trace_callback_start(const void *, bool ipc) {
  if (ipc) local.fetch_add(1, std::memory_order_relaxed);
}
int main(int argc, char **argv) {
#ifdef NATIVE
  rclcpp::init(1,argv);
  wrapper::init(1,argv,true);
#else
  rclcpp::init(1,argv);
#endif
  {
    std::map<std::string,std::unique_ptr<class_loader::ClassLoader>> libs;
    std::vector<rclcpp_components::NodeInstanceWrapper> nodes;
#ifdef NATIVE
    agnocast::AgnocastOnlyCallbackIsolatedExecutor crops;
    agnocast::CallbackIsolatedAgnocastExecutor sync(rclcpp::ExecutorOptions{},1);
    bool has_sync=false, has_crop=false;
#else
    CallbackIsolatedExecutor executor;
#endif
    for(int i=1;i<argc;) {
      if(std::string(argv[i++])!="--part") throw std::runtime_error("missing part");
      const std::string role=argv[i++];
      std::vector<std::string> args;
      while(i<argc && std::string(argv[i])!="--part") args.emplace_back(argv[i++]);
      const bool is_sync=role=="sync", crop=role=="crop";
      const std::string lib=is_sync?"sync":crop?"crop":"endpoint";
      if(!libs.count(lib)) libs[lib]=std::make_unique<class_loader::ClassLoader>("libuniverse_"+lib+".so");
      const std::string type=is_sync?"autoware::pointcloud_preprocessor::PointCloudConcatenateDataSynchronizerComponent":
        crop?"autoware::pointcloud_preprocessor::CropBoxFilterComponent":"benchmark::Endpoint";
      auto factory=libs.at(lib)->createInstance<rclcpp_components::NodeFactory>(
        "rclcpp_components::NodeFactoryTemplate<"+type+">");
      setenv("BENCH_ROLE",role=="tap"?"sub":role.c_str(),1);
      setenv("BENCH_CSV",role=="tap"?getenv("BENCH_TAP"):getenv("BENCH_OUT"),1);
      rclcpp::NodeOptions options;
      options.arguments(args).use_intra_process_comms(getenv("BENCH_IPC")!=nullptr);
      nodes.push_back(factory->create_node_instance(options));
      auto &instance=nodes.back();
#ifdef NATIVE
      if(is_sync) {
        has_sync=true;
        sync.add_node(instance.get_node_base_interface());
      } else {
        has_crop=true;
        auto node=std::static_pointer_cast<wrapper::Node>(instance.get_node_instance());
        crops.add_node(node->get_agnocast_node());
      }
#else
      executor.add_node(instance.get_node_base_interface());
#endif
    }
    std::cout<<"HOST ready nodes="<<nodes.size()<<std::endl;
#ifdef NATIVE
    std::thread worker;
    if(has_crop) worker=std::thread([&]{crops.spin();});
    if(has_sync) sync.spin();
    if(worker.joinable()) worker.join();
#else
    executor.spin();
#endif
    std::cout<<"HOST ipc="<<local.load()<<std::endl;
  }
#ifdef NATIVE
  wrapper::shutdown();
#else
  if(rclcpp::ok()) rclcpp::shutdown();
#endif
}
