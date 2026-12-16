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
int main(int argc,char **argv) {
  rclcpp::init(argc,argv);
  std::string mode=argv[1];
  size_t depth=std::stoul(argv[2]);
  std::ifstream maps("/proc/self/maps");
  bool loaded=false;
  for(std::string line;std::getline(maps,line);)
    if(line.find("/librmw_agnocast.so")!=std::string::npos) {
      require(line.ends_with(argv[3]),"wrong RMW"); loaded=true;
    }
  require(loaded,"RMW missing");
  {
    rclcpp::Node node("lifetime");
    calibrate();
    auto qos=rclcpp::QoS(depth);
    if(mode=="slots" || mode=="early"){
      rclcpp::SubscriptionOptions options;
      options.acceptable_buffer_backends=agnocast_buffer::backend;
      auto sub=node.create_subscription<Image>("images",qos,[](const Image &){},options);
      for(int i=1;i<=4100;++i){
        rclcpp::Publisher<Image>::SharedPtr pub;
        try {
          pub=node.create_publisher<Image>("images",qos);
        } catch (const std::exception & e) {
          std::cout<<"failure at "<<i<<" "<<e.what()<<std::endl;
          require(i==4096,"unexpected boundary");
          std::this_thread::sleep_for(250ms);
          sub.reset();
          sub=node.create_subscription<Image>("images",qos,[](const Image &){},options);
          pub=node.create_publisher<Image>("images",qos);
          std::cout<<"reopened"<<std::endl;
        }
        std::shared_ptr<const std::vector<uint8_t>> view;
        {
          Image msg;
          msg.data.resize(256,i%128);
          pub->publish(msg);
          Image got;
          rclcpp::MessageInfo info;
          until([&]{return sub->take(got,info);});
          view=agnocast_buffer::try_share(got.data);
        }
        require(view && view->back()==i%128,"bad image");
        if(mode=="early") view.reset();
        pub.reset();
        if(view) require(view->back()==i%128,"bad view");
        view.reset();
        if(i%128==0 || i==1 || i==4100){
          std::cout<<"matched after close "<<sub->get_publisher_count()<<std::endl;
          if(i==4100) std::this_thread::sleep_for(100ms);
          if(i==4100) snapshot(mode,i);
        }
      }
    }
  }
  rclcpp::shutdown();
  std::this_thread::sleep_for(250ms);
  auto end=snapshot("shutdown",32);
  require(!end.live,"live after grace");
}
