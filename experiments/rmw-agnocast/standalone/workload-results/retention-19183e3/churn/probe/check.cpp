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
    rclcpp::Publisher<Image>::SharedPtr pub;
    rclcpp::Subscription<Image>::SharedPtr sub;
    std::unique_ptr<agnocast::TypeErasedPublisher> native;
    int deleted=0,received=0;
    for(int i=1;i<=32;++i) {
      if(mode=="native" || mode=="cancel") {
        native=std::make_unique<agnocast::TypeErasedPublisher>(
          "/lifetime","/lifetime_raw",qos.get_rmw_qos_profile());
        require(!native->get_subscription_count(),"native readers");
      } else {
        if(mode=="take") sub=node.create_subscription<Image>("images",qos,[](Image::ConstSharedPtr){});
        if(!pub) pub=node.create_publisher<Image>("images",qos);
        until([&]{return pub->get_subscription_count()==(sub?1u:0u);});
      }
      for(int j=0;j<8;++j) {
        int id=(i-1)*8+j;
        if(native) {
          auto loan=native->borrow_loaned_message(MiB);
          std::memset(loan.get(),id,MiB);
          auto release=[&](void * p){++deleted; ::operator delete(p);};
          if(mode=="cancel") native->cancel_message(std::move(loan),release);
          else native->publish(std::move(loan),release);
        } else {
          if(mode=="ordinary") {
            Image msg;
            msg.data.resize(MiB);
            pub->publish(msg);
          } else {
            auto loan=pub->borrow_loaned_message();
            loan.get().data.resize(MiB);
            loan.get().header.stamp.sec=id;
            pub->publish(std::move(loan));
          }
          if(sub) {
            Image m;
            rclcpp::MessageInfo info;
            until([&]{return sub->take(m,info);});
            require(m.header.stamp.sec==id && m.data.size()==MiB,"wrong delivery");
            ++received;
          }
        }
      }
      sub.reset();
      native.reset();
      if(mode!="steady") pub.reset();
      if(i<=2 || !(i%8)) snapshot(mode,i);
    }
    pub.reset();
    std::this_thread::sleep_for(250ms);
    snapshot("closed",32);
    std::cout<<"result "<<mode<<" depth "<<depth<<" deleted "<<deleted<<" received "<<received<<std::endl;
  }
  rclcpp::shutdown();
  snapshot("shutdown",32);
}
