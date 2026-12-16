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
      for(int i=1;i<=1030;++i){
        auto pub=node.create_publisher<Image>("images",qos);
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
        if(i%128==0 || i==1 || i==1030){
          std::cout<<"matched after close "<<sub->get_publisher_count()<<std::endl;
          snapshot(mode,i);
        }
      }
    } else if(mode=="held"){
      for(int i=1;i<=16;++i){
        rclcpp::SubscriptionOptions options;
        options.acceptable_buffer_backends=agnocast_buffer::backend;
        auto sub=node.create_subscription<Image>("images",qos,[](const Image &){},options);
        auto pub=node.create_publisher<Image>("images",qos);
        std::shared_ptr<const std::vector<uint8_t>> view;
        {
          Image msg;
          msg.data.resize(MiB,i);
          pub->publish(msg);
          Image got;
          rclcpp::MessageInfo info;
          until([&]{return sub->take(got,info);});
          view=agnocast_buffer::try_share(got.data);
        }
        pub.reset();
        require(view && view->size()==MiB && view->front()==i && view->back()==i,"held view");
        if(i==1) snapshot("held_view",i);
        sub.reset();
        require(view->back()==i,"view after reader close");
        view.reset();
        std::this_thread::sleep_for(20ms);
        snapshot("released",i);
      }
    } else if(mode=="rpc"){
      using S=std_srvs::srv::SetBool;
      rclcpp::executors::SingleThreadedExecutor executor;
      executor.add_node(node.get_node_base_interface());
      for(int i=1;i<=16;++i){
        {
          auto server=node.create_service<S>("service",[](std::shared_ptr<S::Request>,std::shared_ptr<S::Response> out){out->message.assign(65536,'Y');});
          auto client=node.create_client<S>("service");
          require(client->wait_for_service(3s),"no server");
          auto future=client->async_send_request(std::make_shared<S::Request>());
          require(executor.spin_until_future_complete(future,3s)==rclcpp::FutureReturnCode::SUCCESS,"no reply");
          require(future.get()->message.size()==65536,"reply");
        }
        std::this_thread::sleep_for(30ms);
        snapshot("rpc",i);
      }
    } else {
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
      if(native) native->remove_and_release([&](void * p){++deleted; ::operator delete(p);});
      native.reset();
      if(mode!="steady") pub.reset();
      if(i<=2 || !(i%8)) snapshot(mode,i);
    }
    pub.reset();
    std::this_thread::sleep_for(250ms);
    snapshot("closed",32);
    std::cout<<"result "<<mode<<" depth "<<depth<<" deleted "<<deleted<<" received "<<received<<std::endl;
  }
  }
  rclcpp::shutdown();
  snapshot("shutdown",32);
}
