#include <std_msgs/msg/string.hpp>
#include <dlfcn.h>
#include <agnocast_buffer/agnocast_buffer.hpp>
#include <std_srvs/srv/set_bool.hpp>
#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_utils.hpp>
#include <rclcpp/rclcpp.hpp>
#include <rclcpp/executors/events_cbg_executor/events_cbg_executor.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <atomic>
#include <thread>
#include <iostream>
#include <fstream>
using Image = sensor_msgs::msg::Image;
using namespace std::chrono_literals;
constexpr size_t MiB = 1u << 20;
void require(bool value, const char * why) {
  if (!value) throw std::runtime_error(why);
}
template<typename F> void until(F predicate) {
  auto deadline = std::chrono::steady_clock::now() + 10s;
  while (!predicate()) {
    require(std::chrono::steady_clock::now() < deadline, "progress timeout");
    std::this_thread::sleep_for(1ms);
  }
}

#include "snapshot.hpp"
#include <cstring>
#include <memory>
int main(int argc, char **argv) {
  rclcpp::init(argc,argv);
  Dl_info info{}; require(dladdr(dlsym(RTLD_DEFAULT,"rcl_node_init"),&info),"rcl path");
  std::cerr<<"loaded "<<info.dli_fname<<std::endl;
  const std::string mode=argv[1];
  const bool traffic=argc>2;
  const bool shared=mode!="separate";
  const bool agno=std::string(rmw_get_implementation_identifier())=="rmw_agnocast";
  std::cout<<"implementation "<<rmw_get_implementation_identifier()<<" mode "<<mode<<" traffic "<<traffic<<std::endl;
  {
    std::vector<std::shared_ptr<rclcpp::Node>> nodes;
    for(int i=0;i<(shared?1:4);++i) nodes.push_back(std::make_shared<rclcpp::Node>("cache"+std::to_string(i),rclcpp::NodeOptions().enable_rosout(mode!="nolog")));
    if(agno) calibrate();
    if(mode=="serialized") {
      using Text = std_msgs::msg::String;
      auto sub = nodes[0]->create_subscription<Text>("serialized", 1, [](const Text &) {});
      auto pub = nodes[0]->create_publisher<Text>("serialized", 1);
      // Little-endian CDR for "abc". Using the serializer here would prewarm the codec.
      const uint8_t bytes[] = {0, 1, 0, 0, 4, 0, 0, 0, 'a', 'b', 'c', 0};
      rclcpp::SerializedMessage wire(sizeof(bytes));
      auto & raw = wire.get_rcl_serialized_message();
      std::memcpy(raw.buffer, bytes, sizeof(bytes));
      raw.buffer_length = sizeof(bytes);
      pub->publish(wire);
      Text received;
      rclcpp::MessageInfo info;
      until([&]{return sub->take(received, info);});
      require(received.data=="abc", "serialized delivery");
    } else if(mode.starts_with("warm") || mode=="many" || mode=="once"){
      for(const std::string lang:{"c","cpp"}){
        if(mode!="warmboth" && mode!="warm"+lang) continue;
        auto module=dlopen(("librcl_interfaces__rosidl_typesupport_"+lang+".so").c_str(),RTLD_NOW);
        require(module,"module");
        using Get=const rosidl_message_type_support_t *(*)();
        auto get=reinterpret_cast<Get>(dlsym(module,("rosidl_typesupport_"+lang+"__get_message_type_support_handle__rcl_interfaces__msg__Log").c_str()));
        require(get,"get handle");
        auto ts=get();
        require(ts->func(ts,("rosidl_typesupport_fastrtps_"+lang).c_str()),"dispatch");
      }
      for(int i=0;i<(mode=="many"?64:1);++i) RCLCPP_ERROR(nodes[0]->get_logger(),"test error %d",i);
    } else if(mode=="force" || mode=="nolog" || mode=="ordered" || mode=="logonly") {
      auto &node=*nodes[0];
      auto seed=node.create_subscription<Image>("seed",1,[](const Image &){});
      std::array<rclcpp::Publisher<Image>::SharedPtr,3> pubs;
      auto make=[&](int i) {
        if(mode=="force" || mode=="nolog") {
          auto set_lane=reinterpret_cast<void(*)(int)>(dlsym(RTLD_DEFAULT,"set_lane"));
          require(set_lane,"interleaver missing");
          set_lane(i);
        }
        pubs[i]=node.create_publisher<Image>("topic"+std::to_string(i),1);
      };
      if(mode=="ordered" || mode=="logonly") {
        for(int i=0;i<3;++i) make(i);
      } else {
        std::thread a(make,0),b(make,1),c(make,2);
        a.join();b.join();c.join();
      }
      for(auto &pub:pubs)pub.reset();
      seed.reset();
      if(mode=="logonly"){
        for(int i=0;i<2;++i)RCLCPP_ERROR(node.get_logger(),"test error %d",i);
      }
    } else {
    std::mutex gate;
    std::vector<std::thread> workers;
    for(int n=0;n<4;++n) workers.emplace_back([&,n]{
      auto &node=*nodes[shared?0:n];
      auto name="lane"+std::to_string(n);
      rclcpp::SubscriptionOptions options;
      if(traffic) options.acceptable_buffer_backends=agnocast_buffer::backend;
      for(int i=1;i<=256;++i){
        std::unique_lock lock(gate,std::defer_lock);
        if(mode=="serial") lock.lock();
        auto sub=node.create_subscription<Image>(name,1,[](const Image &){},options);
        auto pub=node.create_publisher<Image>(name,1);
        if(lock.owns_lock()) lock.unlock();
        Image msg,got;
        std::shared_ptr<const std::vector<uint8_t>> view;
        if(traffic) {
          msg.data.resize(4096,i%128);
          pub->publish(msg);
          rclcpp::MessageInfo info;
          until([&]{return sub->take(got,info);});
          view=agnocast_buffer::try_share(got.data);
        }
        if(mode=="serial" || mode=="close") lock.lock();
        pub.reset();
        sub.reset();
        if(traffic) require(view && view->back()==i%128,"lane");
      }
    });
    for(auto &t:workers)t.join();
    }
  }
  rclcpp::shutdown();
  if(agno){
    std::this_thread::sleep_for(250ms);
    auto end=snapshot("shutdown",0);
    if(end.live) {std::this_thread::sleep_for(2s); snapshot("late",0); return 3;}
  }
}
